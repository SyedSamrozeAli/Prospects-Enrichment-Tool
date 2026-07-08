# verify-app.py — thin Flask layer over the verifier engine (see verifier/)

import csv
import io
import threading
import time
import uuid

from flask import Flask, request, jsonify, Response
from flask_cors import CORS

from verifier.engine import run_batch
from verifier.smtp_probe import is_smtp_available
from verifier.result import RESULT_COLUMNS

import leads_io
from enricher.sheet import NEW_COLUMNS as ENRICH_EXTRA_COLUMNS
from enricher.pipeline_driver import run_enrichment_batch, run_full_pipeline

app = Flask(__name__)
CORS(app)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB upload cap

EMAIL_FIELD_CANDIDATES = {"email", "emailaddress", "mail", "workemail", "businessemail", "e-mail"}
JOB_TTL_SECONDS = 2 * 60 * 60  # purge finished jobs after 2 hours

data = {}
data_lock = threading.Lock()

smtp_ready = is_smtp_available()
if smtp_ready:
    print("[SMTP OK] Port 25 is reachable - live mailbox verification is active.")
else:
    print("[SMTP BLOCKED] Port 25 is blocked on this network - running in offline mode.")
    print("  Results will use 'unknown' + a confidence score instead of a false 'valid'.")


def _cleanup_old_jobs():
    cutoff = time.time() - JOB_TTL_SECONDS
    with data_lock:
        stale = [jid for jid, job in data.items() if job.get("created_at", 0) < cutoff]
        for jid in stale:
            del data[jid]


def _detect_email_field(fieldnames):
    for f in fieldnames:
        key = f.lower().strip().replace("-", "").replace("_", "").replace(" ", "")
        if key in EMAIL_FIELD_CANDIDATES:
            return f
    return None


def _matches_filter(result, filter_type):
    if result is None:
        return False
    if filter_type == "all":
        return True
    if filter_type == "non_role":
        return not result.is_role
    return result.status == filter_type


def _build_csv(rows, results, filter_type):
    base_fields = list(rows[0].keys()) if rows else []
    fieldnames = base_fields + RESULT_COLUMNS
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row, result in zip(rows, results):
        if not _matches_filter(result, filter_type):
            continue
        merged = dict(row)
        merged.update(result.as_row())
        writer.writerow(merged)
    return output.getvalue()


@app.route("/verify", methods=["POST"])
def verify():
    _cleanup_old_jobs()

    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["file"]

    raw_bytes = file.read()
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw_bytes.decode("latin-1")

    reader = list(csv.DictReader(io.StringIO(content)))
    if not reader:
        return jsonify({"error": "CSV is empty or has no data rows"}), 400

    email_field = _detect_email_field(reader[0].keys())
    if not email_field:
        return jsonify({"error": "No email column found. Expected a column named 'email' (or similar)."}), 400

    total = len(reader)
    job_id = str(uuid.uuid4())

    job = {
        "type": "verify",
        "total": total,
        "progress_total": total,
        "completed": 0,
        "cancel": False,
        "rows": reader,
        "results": [None] * total,
        "email_field": email_field,
        "filename": file.filename,
        "log": "",
        "phase": "pass1",
        "retry_count": 0,
        "done": False,
        "created_at": time.time(),
    }
    with data_lock:
        data[job_id] = job

    def on_progress(completed, progress_total, result):
        job["completed"] = completed
        job["progress_total"] = progress_total
        job["log"] = f"{result.email} → {result.status} ({result.reason})"

    def on_phase(phase, extra):
        job["phase"] = phase
        if phase == "waiting" or phase == "pass2":
            job["retry_count"] = extra.get("retry_count", 0)

    def should_cancel():
        return job["cancel"]

    def run():
        results = run_batch(reader, email_field, on_progress, should_cancel, on_phase)
        job["results"] = results
        job["done"] = True

    threading.Thread(target=run, daemon=True).start()

    return jsonify({"job_id": job_id, "total": total, "smtp_available": smtp_ready})


def _log_line_for(item):
    if isinstance(item, dict):
        clinic = item.get("clinic", "")
        wedge = item.get("primary_wedge", "")
        return f"{clinic} → {wedge}" if wedge else clinic
    return f"{getattr(item, 'email', '?')} → {getattr(item, 'status', '?')} ({getattr(item, 'reason', '')})"


@app.route("/enrich", methods=["POST"])
def enrich_route():
    _cleanup_old_jobs()

    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["file"]
    try:
        priority_count = int(request.form.get("priority_count", 20))
    except ValueError:
        priority_count = 20

    raw_bytes = file.read()
    try:
        header, rows = leads_io.read_leads_from_bytes(raw_bytes, file.filename)
    except Exception as exc:
        return jsonify({"error": f"Could not parse file: {exc}"}), 400
    if not rows:
        return jsonify({"error": "File is empty or has no data rows"}), 400

    total = len(rows)
    job_id = str(uuid.uuid4())

    job = {
        "type": "enrich",
        "total": total,
        "progress_total": total,
        "completed": 0,
        "cancel": False,
        "input_header": header,
        "result_rows": None,
        "filename": file.filename,
        "log": "",
        "phase": "dedupe",
        "done": False,
        "created_at": time.time(),
    }
    with data_lock:
        data[job_id] = job

    def on_progress(completed, progress_total, item):
        job["completed"] = completed
        job["progress_total"] = progress_total
        job["log"] = _log_line_for(item)

    def on_phase(phase, extra):
        job["phase"] = phase
        if extra and "total" in extra:
            job["completed"] = 0
            job["progress_total"] = extra["total"]

    def should_cancel():
        return job["cancel"]

    def run():
        result_rows = run_enrichment_batch(rows, priority_count, on_progress, should_cancel, on_phase)
        job["result_rows"] = result_rows
        job["done"] = True

    threading.Thread(target=run, daemon=True).start()

    return jsonify({"job_id": job_id, "total": total})


@app.route("/pipeline", methods=["POST"])
def pipeline_route():
    _cleanup_old_jobs()

    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["file"]
    try:
        priority_count = int(request.form.get("priority_count", 20))
    except ValueError:
        priority_count = 20

    raw_bytes = file.read()
    try:
        header, rows = leads_io.read_leads_from_bytes(raw_bytes, file.filename)
    except Exception as exc:
        return jsonify({"error": f"Could not parse file: {exc}"}), 400
    if not rows:
        return jsonify({"error": "File is empty or has no data rows"}), 400

    email_field = leads_io.detect_email_field(header)
    if not email_field:
        return jsonify({"error": "No email column found. Expected a column named 'email' (or similar)."}), 400

    total = len(rows)
    job_id = str(uuid.uuid4())

    job = {
        "type": "pipeline",
        "total": total,
        "progress_total": total,
        "completed": 0,
        "cancel": False,
        "input_header": header,
        "kept_rows": None,
        "dropped_rows": None,
        "filename": file.filename,
        "log": "",
        "phase": "pass1",
        "done": False,
        "created_at": time.time(),
    }
    with data_lock:
        data[job_id] = job

    def on_progress(completed, progress_total, item):
        job["completed"] = completed
        job["progress_total"] = progress_total
        job["log"] = _log_line_for(item)

    def on_phase(phase, extra):
        job["phase"] = phase
        if extra and "total" in extra:
            job["completed"] = 0
            job["progress_total"] = extra["total"]

    def should_cancel():
        return job["cancel"]

    def run():
        result = run_full_pipeline(rows, email_field, priority_count, on_progress, should_cancel, on_phase)
        job["kept_rows"] = result["kept"]
        job["dropped_rows"] = result["dropped"]
        job["done"] = True

    threading.Thread(target=run, daemon=True).start()

    return jsonify({"job_id": job_id, "total": total, "smtp_available": smtp_ready})


def _counts_for(job):
    job_type = job.get("type", "verify")

    if job_type == "verify":
        counts = {"valid": 0, "invalid": 0, "risky": 0, "unknown": 0}
        for r in job["results"]:
            if r is not None:
                counts[r.status] = counts.get(r.status, 0) + 1
        return counts

    if not job["done"]:
        return {}  # rows are reassigned mid-run (dedupe/enrich) - not safe to inspect until final

    if job_type == "enrich":
        rows = job.get("result_rows") or []
    else:
        rows = (job.get("kept_rows") or []) + (job.get("dropped_rows") or [])

    counts = {}
    for r in rows:
        key = r.get("primary_wedge") or r.get("reason") or "unknown"
        counts[key] = counts.get(key, 0) + 1
    return counts


@app.route("/progress")
def progress():
    job_id = request.args.get("job_id")
    job = data.get(job_id)
    if not job:
        return jsonify({"error": "Invalid job ID"}), 404

    progress_total = job.get("progress_total") or job["total"] or 1
    percent = int((job["completed"] / progress_total) * 100)
    return jsonify({
        "percent": percent,
        "row": job["completed"],
        "total": job["total"],
        "progress_total": progress_total,
        "phase": job.get("phase", "pass1"),
        "retry_count": job.get("retry_count", 0),
        "done": job["done"],
        "canceled": job["cancel"],
        "smtp_available": smtp_ready,
        "counts": _counts_for(job),
        "job_type": job.get("type", "verify"),
    })


@app.route("/log")
def log():
    job_id = request.args.get("job_id")
    job = data.get(job_id, {})
    return Response(job.get("log", ""), mimetype="text/plain")


@app.route("/cancel", methods=["POST"])
def cancel():
    job_id = request.args.get("job_id")
    job = data.get(job_id)
    if job:
        job["cancel"] = True
    return "", 204


def _base_name(filename: str) -> str:
    return filename.rsplit(".", 1)[0] if "." in filename else filename


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@app.route("/download")
def download():
    job_id = request.args.get("job_id")
    filter_type = request.args.get("type", "all")
    job = data.get(job_id)
    if not job:
        return "Invalid job ID", 404
    if not job["done"]:
        return "Job still running", 409

    job_type = job.get("type", "verify")

    if job_type == "verify":
        csv_text = _build_csv(job["rows"], job["results"], filter_type)
        download_name = f"{filter_type}-{job['filename']}"
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={download_name}"},
        )

    if job_type == "enrich":
        header = job["input_header"] + [c for c in ENRICH_EXTRA_COLUMNS if c not in job["input_header"]]
        rows = job.get("result_rows") or []
        download_name = f"enriched-{_base_name(job['filename'])}.xlsx"
    else:  # pipeline
        if filter_type == "dropped":
            header = job["input_header"] + [c for c in RESULT_COLUMNS if c not in job["input_header"]]
            rows = job.get("dropped_rows") or []
            download_name = f"dropped-{_base_name(job['filename'])}.xlsx"
        else:
            extra = RESULT_COLUMNS + ["verification_tier"] + ENRICH_EXTRA_COLUMNS
            header = job["input_header"] + [c for c in extra if c not in job["input_header"]]
            rows = job.get("kept_rows") or []
            download_name = f"enriched-{_base_name(job['filename'])}.xlsx"

    data_bytes = leads_io.rows_to_xlsx_bytes(header, rows)
    return Response(
        data_bytes,
        mimetype=XLSX_MIME,
        headers={"Content-Disposition": f"attachment; filename={download_name}"},
    )


if __name__ == "__main__":
    app.run(port=5050)
