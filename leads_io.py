# leads_io.py — format-agnostic (csv/xlsx) lead I/O, usable both from a
# filesystem path (CLI scripts) and from raw upload bytes (Flask routes,
# which receive a byte stream rather than a path).

import csv
import io

import openpyxl

EMAIL_FIELD_CANDIDATES = {"email", "emailaddress", "mail", "workemail", "businessemail", "e-mail"}


def detect_email_field(fieldnames) -> str | None:
    for f in fieldnames:
        key = f.lower().strip().replace("-", "").replace("_", "").replace(" ", "")
        if key in EMAIL_FIELD_CANDIDATES:
            return f
    return None


def _read_csv_bytes(raw_bytes: bytes) -> tuple[list[str], list[dict]]:
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw_bytes.decode("latin-1")
    reader = list(csv.DictReader(io.StringIO(content)))
    header = list(reader[0].keys()) if reader else []
    return header, reader


def _read_xlsx_bytes(raw_bytes: bytes) -> tuple[list[str], list[dict]]:
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(rows)]
    leads = []
    for row in rows:
        if all(cell is None for cell in row):
            continue
        leads.append({header[i]: ("" if row[i] is None else row[i]) for i in range(len(header))})
    wb.close()
    return header, leads


def read_leads_from_bytes(raw_bytes: bytes, filename: str) -> tuple[list[str], list[dict]]:
    if filename.lower().endswith(".xlsx"):
        return _read_xlsx_bytes(raw_bytes)
    return _read_csv_bytes(raw_bytes)


def read_leads_from_path(path: str) -> tuple[list[str], list[dict]]:
    with open(path, "rb") as f:
        raw_bytes = f.read()
    return read_leads_from_bytes(raw_bytes, path)


def rows_to_csv_bytes(header: list[str], rows: list[dict]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=header)
    writer.writeheader()
    for row in rows:
        writer.writerow({col: row.get(col, "") for col in header})
    return output.getvalue().encode("utf-8")


def rows_to_xlsx_bytes(header: list[str], rows: list[dict]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(header)
    for row in rows:
        ws.append([row.get(col, "") for col in header])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def write_leads_to_path(path: str, header: list[str], rows: list[dict]) -> None:
    if path.lower().endswith(".xlsx"):
        data = rows_to_xlsx_bytes(header, rows)
    else:
        data = rows_to_csv_bytes(header, rows)
    with open(path, "wb") as f:
        f.write(data)
