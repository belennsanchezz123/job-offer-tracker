"""Your application tracker: an Excel file that grows with every run.

The program only ADDS new offers at the end. It never changes existing rows,
so the "Estado" and "Notas" columns you fill in are never overwritten.

If the file is open in Excel (Windows locks it), the new rows are kept in a
pending file and added on the next run, so nothing is lost.

SECURITY:
- Text from offers is always written as text, never as a formula
  (an offer titled "=HYPERLINK(...)" cannot run anything in Excel).
- Only https:// links become clickable.
- The file lives in output/, which is in .gitignore: your applications stay private.
"""

import json
import logging
from datetime import date
from pathlib import Path

from .history import offer_key
from .models import JobOffer, MatchResult

log = logging.getLogger("tracker.applications")

COLUMNS = ["Fecha", "Puesto", "Empresa", "Ciudad", "Salario", "Nota", "Motivo",
           "Enlace", "Estado", "Notas", "id"]
STATUSES = ["Nueva", "Aplicada", "Entrevista", "Oferta", "Rechazada", "Descartada"]
WIDTHS = {"A": 11, "B": 32, "C": 22, "D": 18, "E": 18, "F": 7, "G": 50, "H": 12, "I": 13, "J": 40}


def to_row(offer: JobOffer, match: MatchResult) -> list:
    return [date.today().isoformat(), offer.title, offer.company, offer.location,
            offer.salary or "", match.score, match.reason, offer.url or "",
            STATUSES[0], "", offer_key(offer)]


def _new_workbook():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Candidaturas"
    ws.append(COLUMNS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E79")
    ws.freeze_panes = "A2"
    for col, width in WIDTHS.items():
        ws.column_dimensions[col].width = width
    ws.column_dimensions["K"].hidden = True  # the id: used to avoid duplicates
    # The status column is a drop-down list.
    status = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=True)
    ws.add_data_validation(status)
    status.add("I2:I5000")
    ws.auto_filter.ref = "A1:J1"
    return wb


def _write_row(ws, values: list) -> None:
    from openpyxl.styles import Alignment

    ws.append([None] * len(values))
    r = ws.max_row
    for c, value in enumerate(values, start=1):
        cell = ws.cell(row=r, column=c, value=value)
        if isinstance(value, str):
            cell.data_type = "s"  # always text, never a formula
        cell.alignment = Alignment(vertical="top", wrap_text=(c == COLUMNS.index("Motivo") + 1))
    link = values[COLUMNS.index("Enlace")]
    cell = ws.cell(row=r, column=COLUMNS.index("Enlace") + 1)
    if isinstance(link, str) and link.startswith("https://"):
        cell.hyperlink = link
        cell.value = "Abrir oferta"
        cell.style = "Hyperlink"
    elif link:
        cell.value = ""  # not https: do not make it clickable or keep it


def _pending_path(path: Path) -> Path:
    return path.with_name(path.stem + "_pending.json")


def add_to_tracker(rows: list[tuple[JobOffer, MatchResult]], path: Path) -> int:
    """Append new offers to the Excel tracker. Returns how many rows were added."""
    from openpyxl import load_workbook

    pending_file = _pending_path(path)
    pending = json.loads(pending_file.read_text(encoding="utf-8")) if pending_file.exists() else []
    new_rows = pending + [to_row(o, m) for o, m in rows]
    if not new_rows:
        return 0

    try:
        wb = load_workbook(path) if path.exists() else _new_workbook()
        ws = wb.active
        id_col = COLUMNS.index("id") + 1
        existing = {ws.cell(row=r, column=id_col).value for r in range(2, ws.max_row + 1)}
        added = 0
        for values in new_rows:
            if values[-1] in existing:
                continue  # already in your tracker
            _write_row(ws, values)
            existing.add(values[-1])
            added += 1
        path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(path)
    except PermissionError:
        # Windows locks the file while it is open in Excel.
        pending_file.parent.mkdir(parents=True, exist_ok=True)
        pending_file.write_text(json.dumps(new_rows, ensure_ascii=False), encoding="utf-8")
        log.warning("%s is open in Excel; %d offer(s) saved for the next run", path.name, len(new_rows))
        return 0

    pending_file.unlink(missing_ok=True)
    log.info("Added %d offer(s) to %s", added, path)
    return added
