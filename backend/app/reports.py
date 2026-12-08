"""Filtered retained observation history and formula-safe Excel reports."""
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from . import storage

TAIPEI = timezone(timedelta(hours=8))
def event_query(plate="", zone=None, direction=None, decision=None, source_kind=None,
                start=None, end=None, limit=50, offset=0, retention_cutoff=None):
    filters, args = [], []
    if retention_cutoff is not None:
        filters.append('events.occurred_at>=?')
        args.append(retention_cutoff)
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
    return {"total":total,"items":[storage.public_event(r) for r in rows],"limit":limit,"offset":offset}

def workbook(rows):
    import xlsxwriter
    out = BytesIO()
    with xlsxwriter.Workbook(out, {"in_memory": True, "strings_to_formulas": False,
                                  "strings_to_urls": False}) as book:
        sheet = book.add_worksheet("Access events")
        header = book.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#173F60"})
        dtfmt = book.add_format({"num_format": "yyyy/mm/dd hh:mm:ss"})
        pctfmt = book.add_format({"num_format": "0.0%"})
        sheet.write_row(0,0,["Event ID","Time (Asia/Taipei)","Plate","Location","Direction",
                              "Decision","Source","OCR score","Camera"],header)
        for i,r in enumerate(rows,1):
            dt=datetime.fromisoformat(r["occurred_at"])
            if dt.tzinfo is None:
                dt=dt.replace(tzinfo=timezone.utc)
            sheet.write_number(i,0,r["id"])
            sheet.write_datetime(i,1,dt.astimezone(TAIPEI).replace(tzinfo=None),dtfmt)
            for j,key in enumerate(("plate","zone","direction","decision","source_kind"),2):
                sheet.write_string(i,j,str(r[key]))
            sheet.write_number(i,7,float(r["confidence"]),pctfmt)
            sheet.write_string(i,8,r["camera_name"] or "")
        for i,width in enumerate([12,24,16,14,18,20,15,15,34]):
            sheet.set_column(i,i,width)
        sheet.freeze_panes(1,0)
        sheet.autofilter(0,0,len(rows),8)
        info=book.add_worksheet("Notes")
        for i,note in enumerate([
            "Observation only — not proof that a gate opened or a vehicle crossed.",
            "TEST = uploaded image; CAMERA = live recognition observation.",
            "OCR score is not a calibrated probability of correct identification.",
            "Times displayed in Taiwan local time (UTC+08:00)."]):
            info.write_string(i,0,note)
        info.set_column(0,0,100)
    return out.getvalue()
