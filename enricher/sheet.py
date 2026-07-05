import openpyxl

NEW_COLUMNS = [
    "booking_method", "booking_vendor", "signature_service", "languages",
    "existing_automation", "site_tech_maturity", "phone_number",
    "independent_vs_chain", "call_volume_proxy", "appointment_dependency",
    "missed_call_evidence", "after_hours_gap", "review_themes",
    "decision_maker_role", "recent_news_hook", "brand_voice",
    "primary_wedge", "personalization_hook", "research_status", "notes",
]


def read_leads(path: str) -> tuple[list[str], list[dict]]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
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


def write_leads(path: str, original_header: list[str], leads: list[dict], extra_columns: list[str] = NEW_COLUMNS) -> None:
    fieldnames = original_header + extra_columns
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(fieldnames)
    for lead in leads:
        ws.append([lead.get(col, "") for col in fieldnames])
    wb.save(path)
