#!/usr/bin/env python3
"""بناء شيت والتحقق من قيمه المحسوبة.

Build and verify an .xlsx from a JSON spec. Formulas are written as formulas,
every row is checked against the column count before writing, and the saved file
is re-opened. When a spreadsheet engine is installed the file is recalculated and
the computed values are compared against the expected arithmetic from the spec;
without an engine the run says so instead of implying the numbers were verified.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter, column_index_from_string
except ImportError:
    print("openpyxl is missing: install it or run this where it is available", file=sys.stderr)
    sys.exit(2)

NAVY = "FF1B2B4B"
IVORY = "FFF4ECDA"
SAND = "FFE4D8C0"


class SpecError(ValueError):
    pass


def validate_rows(sh):
    cols = sh["columns"]
    for i, row in enumerate(sh.get("rows", []), start=2):
        if len(row) != len(cols):
            raise SpecError("sheet %r row %d has %d cells, %d columns are defined"
                            % (sh.get("name", "?"), i, len(row), len(cols)))


def build(spec, out):
    wb = Workbook()
    wb.remove(wb.active)
    for sh in spec["sheets"]:
        validate_rows(sh)
        ws = wb.create_sheet(sh.get("name", "ورقة")[:31])
        if spec.get("rtl", True):
            ws.sheet_view.rightToLeft = True
        cols = sh["columns"]
        for i, c in enumerate(cols, start=1):
            cell = ws.cell(row=1, column=i, value=c["header"])
            cell.font = Font(bold=True, color=IVORY)
            cell.fill = PatternFill("solid", fgColor=NAVY)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            ws.column_dimensions[get_column_letter(i)].width = c.get("width", 16)
        for r, row in enumerate(sh["rows"], start=2):
            for i, val in enumerate(row, start=1):
                cell = ws.cell(row=r, column=i, value=val)
                if isinstance(val, (int, float)) or (isinstance(val, str) and val.startswith("=")):
                    cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right" if spec.get("rtl", True) else "left")
        totals = sh.get("totals")
        if totals:
            tr = len(sh["rows"]) + 3
            lab = ws.cell(row=tr, column=1, value=totals.get("label", "الإجمالي"))
            lab.font = Font(bold=True, color=NAVY)
            last_col = len(cols)
            formula = totals.get("formula") or "=SUM(%s2:%s%d)" % (
                get_column_letter(last_col), get_column_letter(last_col), len(sh["rows"]) + 1)
            fcell = ws.cell(row=tr, column=last_col, value=formula)
            fcell.font = Font(bold=True, color=NAVY)
            fcell.fill = PatternFill("solid", fgColor=SAND)
            fcell.number_format = "#,##0.00"
            if sh.get("notes"):
                ws.cell(row=tr + 2, column=1, value=str(sh["notes"]))
        ws.freeze_panes = "A2"
    wb.save(out)
    return out


def _cell_num(rows, col, row, seen=()):
    """Resolve one cell to a number, following formulas inside the sheet.

    A totals formula like =SUM(D2:D3) sits on top of cells that are themselves
    formulas (=B2*C2). Reading only literal numbers there made every total
    compare against 0 and reported a false mismatch, so formulas are resolved
    recursively here, with a cycle guard.
    """
    key = (col, row)
    if key in seen:
        return 0.0
    r = row - 2
    if r < 0 or r >= len(rows):
        return 0.0
    c = column_index_from_string(col) - 1
    if c < 0 or c >= len(rows[r]):
        return 0.0
    val = rows[r][c]
    if isinstance(val, (int, float)):
        return float(val)
    if not (isinstance(val, str) and val.startswith("=")):
        return 0.0
    expr = val[1:].replace(" ", "").upper()
    seen = tuple(seen) + (key,)
    m = re.fullmatch(r"([A-Z]+)(\d+)\*([A-Z]+)(\d+)", expr)
    if m:
        a_col, a_row, b_col, b_row = m.groups()
        return _cell_num(rows, a_col, int(a_row), seen) * _cell_num(rows, b_col, int(b_row), seen)
    m = re.fullmatch(r"SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)", expr)
    if m:
        c1, r1, _c2, r2 = m.groups()
        return sum(_cell_num(rows, c1, rr, seen) for rr in range(int(r1), int(r2) + 1))
    return 0.0


def expected(spec):
    """Arithmetic the spec implies, for the simple formulas we generate."""
    exp = {}
    for sh in spec["sheets"]:
        name = sh.get("name", "ورقة")[:31]
        rows = sh.get("rows", [])
        ncol = len(sh["columns"])
        for r, row in enumerate(rows, start=2):
            for c, val in enumerate(row, start=1):
                if isinstance(val, str) and val.startswith("="):
                    exp[(name, get_column_letter(c), r)] = _cell_num(rows, get_column_letter(c), r)
        if sh.get("totals"):
            formula = sh["totals"].get("formula") or "=SUM(%s2:%s%d)" % (
                get_column_letter(ncol), get_column_letter(ncol), len(rows) + 1)
            m = re.fullmatch(r"=SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)", formula.replace(" ", ""))
            if m:
                c1, r1, _c2, r2 = m.groups()
                total = sum(_cell_num(rows, c1, rr) for rr in range(int(r1), int(r2) + 1))
                exp[(name, get_column_letter(ncol), len(rows) + 3)] = total
    return exp


def recalc(path, tmpdir):
    engine = shutil.which("soffice") or shutil.which("libreoffice")
    if not engine:
        return None
    try:
        subprocess.run([engine, "--headless", "--calc", "--convert-to", "xlsx",
                        "--outdir", tmpdir, path], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    out = os.path.join(tmpdir, os.path.basename(path))
    return out if os.path.isfile(out) else None


def verify(path, spec, require_recalc=False):
    wb = load_workbook(path)
    report = {"file": path, "sheets": [], "formulas": 0, "recalculated": False, "mismatches": []}
    for ws in wb.worksheets:
        n = sum(1 for row in ws.iter_rows() for c in row
                if isinstance(c.value, str) and c.value.startswith("="))
        report["formulas"] += n
        report["sheets"].append({"name": ws.title, "rows": ws.max_row, "cols": ws.max_column,
                                 "rtl": bool(ws.sheet_view.rightToLeft), "formulas": n})
    tmp = tempfile.mkdtemp()
    try:
        recalced = recalc(path, tmp)
        if recalced:
            wbv = load_workbook(recalced, data_only=True)
            report["recalculated"] = True
            exp = expected(spec)
            for (sheet, col, row), want in exp.items():
                if sheet not in wbv.sheetnames:
                    continue
                got = wbv[sheet]["%s%d" % (col, row)].value
                try:
                    if abs(float(got) - want) > 0.005:
                        report["mismatches"].append({"sheet": sheet, "cell": "%s%d" % (col, row),
                                                     "expected": want, "got": got})
                except (TypeError, ValueError):
                    report["mismatches"].append({"sheet": sheet, "cell": "%s%d" % (col, row),
                                                 "expected": want, "got": got})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    report["ok"] = not report["mismatches"]
    if require_recalc and not report["recalculated"]:
        report["ok"] = False
        report["error"] = "no spreadsheet engine available, computed values could not be verified"
    print(json.dumps(report, ensure_ascii=False, indent=1, default=str))
    return 0 if report["ok"] else 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--require-recalc", action="store_true")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    try:
        build(spec, a.out)
    except SpecError as e:
        print("SPEC FAIL: %s" % e, file=sys.stderr)
        return 4
    return verify(a.out, spec, a.require_recalc)


if __name__ == "__main__":
    sys.exit(main())
