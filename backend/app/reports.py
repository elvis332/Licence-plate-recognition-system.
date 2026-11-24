"""Filtered retained observation history and formula-safe Excel reports."""
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from . import storage

TAIPEI = timezone(timedelta(hours=8))
def event_query(plate="", zone=None, direction=None, decision=None, source_kind=None,
                start=None, end=None, limit=50, offset=0):
    filters, args = [], []
    if plate:
        from .recognition import normalize_plate
        normalized = normalize_plate(plate)
        if not normalized:
            raise ValueError("Plate search must contain letters or digits")
        filters.append("events.plate LIKE ?")
        args.append("%"+normalized+"%")
    for key,value in (("zone",zone),("direction",direction),("decision",decision),("source_kind",source_kind)):
        if value:
            filters.append("events."+key+"=?")
            args.append(value)
    if start and end and start > end:
        raise ValueError("Start date must not exceed end date")
    if start:
        filters.append("events.occurred_at>=?")
        args.append(datetime.combine(start,time.min,TAIPEI).astimezone(timezone.utc).isoformat(timespec="seconds"))
    if end:
        if end == date.max:
            raise ValueError("End date is out of range")
        filters.append("events.occurred_at<?")
        args.append(datetime.combine(end+timedelta(days=1),time.min,TAIPEI).astimezone(timezone.utc).isoformat(timespec="seconds"))
    where = " WHERE "+" AND ".join(filters) if filters else ""
    with storage.db() as conn:
        conn.execute("BEGIN")
        total = conn.execute("SELECT COUNT(*) FROM events"+where,args).fetchone()[0]
        rows = conn.execute("SELECT events.*, cameras.name AS camera_name FROM events "
            "LEFT JOIN cameras ON events.camera_id=cameras.id"+where+
            " ORDER BY events.id DESC LIMIT ? OFFSET ?", [*args,limit,offset]).fetchall()
    return {"total":total,"items":[dict(r) for r in rows],"limit":limit,"offset":offset}

def workbook(rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    sheet = book.active
    sheet.title = "Access events"
    sheet.append(["Event ID","Time (Asia/Taipei)","Plate","Location","Direction",
                  "Decision","Source","OCR score","Camera"])
    for r in rows:
        dt = datetime.fromisoformat(r["occurred_at"])
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        sheet.append([r["id"],dt.astimezone(TAIPEI).replace(tzinfo=None),r["plate"],r["zone"],
            r["direction"],r["decision"],r["source_kind"],r["confidence"],r["camera_name"] or ""])
        # Explicit text cells prevent camera names or other strings becoming formulas.
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value,str):
                cell.data_type = "s"
        sheet.cell(sheet.max_row,2).number_format = "yyyy/mm/dd hh:mm:ss"
        sheet.cell(sheet.max_row,8).number_format = "0.0%"
    for cell in sheet[1]:
        cell.font = Font(bold=True,color="FFFFFF")
        cell.fill = PatternFill("solid",fgColor="173F60")
    for i,width in enumerate([12,24,16,14,18,20,15,15,34],1):
        sheet.column_dimensions[get_column_letter(i)].width=width
    sheet.freeze_panes="A2"
    sheet.auto_filter.ref=sheet.dimensions
    info=book.create_sheet("Notes")
    info.append(["Observation only — not proof that a gate opened or a vehicle crossed."])
    info.append(["TEST = uploaded image; CAMERA = live recognition observation."])
    info.append(["OCR score is not a calibrated probability of correct identification."])
    info.append(["Times displayed in Taiwan local time (UTC+08:00)."])
    info.column_dimensions["A"].width=100
    out=BytesIO()
    book.save(out)
    return out.getvalue()
