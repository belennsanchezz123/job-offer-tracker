"""The Excel tracker: only adds, keeps your marks, survives a locked file."""

from pathlib import Path

import pytest
from openpyxl import load_workbook

from tracker.applications import COLUMNS, STATUSES, add_to_tracker
from tracker.io import safe_cell
from tracker.models import JobOffer, MatchResult

A = JobOffer(title="AI Specialist", company="Nova", location="Dubai",
             url="https://www.linkedin.com/jobs/view/1")
B = JobOffer(title="Data Scientist", company="Falcon", location="Abu Dhabi")
M = MatchResult(score=80, reason="Good fit.")


def col(name):
    return COLUMNS.index(name) + 1


def test_new_file_has_header_dropdown_and_link(tmp_path):
    path = tmp_path / "applications.xlsx"
    assert add_to_tracker([(A, M)], path) == 1
    ws = load_workbook(path).active
    assert [c.value for c in ws[1]] == COLUMNS
    assert ws.cell(row=2, column=col("Estado")).value == STATUSES[0]
    assert ws.cell(row=2, column=col("Enlace")).hyperlink.target == A.url
    assert ws.data_validations.dataValidation  # the status drop-down exists


def test_your_marks_are_kept_and_duplicates_skipped(tmp_path):
    path = tmp_path / "applications.xlsx"
    add_to_tracker([(A, M)], path)
    wb = load_workbook(path)
    wb.active.cell(row=2, column=col("Estado"), value="Aplicada")
    wb.active.cell(row=2, column=col("Notas"), value="Sent CV on Monday")
    wb.save(path)

    assert add_to_tracker([(A, M), (B, M)], path) == 1  # A is already there
    ws = load_workbook(path).active
    assert ws.max_row == 3
    assert ws.cell(row=2, column=col("Estado")).value == "Aplicada"
    assert ws.cell(row=2, column=col("Notas")).value == "Sent CV on Monday"
    assert ws.data_validations.dataValidation  # drop-down survives the update


def test_offer_text_is_never_a_formula(tmp_path):
    path = tmp_path / "applications.xlsx"
    evil = JobOffer(title='=HYPERLINK("http://evil.example","Click")', company="X", location="Y",
                    url="javascript:alert(1)")
    add_to_tracker([(evil, M)], path)
    ws = load_workbook(path).active
    title = ws.cell(row=2, column=col("Puesto"))
    assert title.data_type == "s"  # stored as text
    link = ws.cell(row=2, column=col("Enlace"))
    assert link.hyperlink is None and not link.value  # only https links are kept


def test_csv_cells_cannot_start_a_formula():
    assert safe_cell("=1+1") == "'=1+1"
    assert safe_cell("AI Specialist") == "AI Specialist"
    assert safe_cell(80) == 80


def test_locked_file_keeps_offers_for_next_run(tmp_path, monkeypatch):
    path = tmp_path / "applications.xlsx"
    import openpyxl.workbook.workbook as wbmod

    def locked(self, filename):
        raise PermissionError("file is open in Excel")

    monkeypatch.setattr(wbmod.Workbook, "save", locked)
    assert add_to_tracker([(A, M)], path) == 0
    assert (tmp_path / "applications_pending.json").exists()

    monkeypatch.undo()  # Excel closed
    assert add_to_tracker([(B, M)], path) == 2  # pending A + new B
    assert not (tmp_path / "applications_pending.json").exists()
