"""Small stdlib-only reader and writer for simple Excel .xlsx Field workbooks."""
from __future__ import annotations

import io
import math
import posixpath
import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

NOT_XLSX = "This file is not a real .xlsx file. Save the sheet again as .xlsx and try again."
_MAX_PART_BYTES = 20_000_000

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"""
_ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""
_WORKBOOK_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>"""


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _attr(el, name):
    for key, value in el.attrib.items():
        if _local(key) == name:
            return value
    return None


def _all_text(el):
    if el is None:
        return ""
    return "".join((t.text or "") for t in el.iter() if _local(t.tag) == "t")


def _part(zf, names, name):
    if name not in names:
        return None
    info = zf.getinfo(name)
    if info.file_size > _MAX_PART_BYTES:
        raise ValueError(NOT_XLSX)
    try:
        return ET.fromstring(zf.read(info))
    except (ET.ParseError, RuntimeError, ValueError, zipfile.BadZipFile, KeyError, OSError):
        raise ValueError(NOT_XLSX) from None


def _col_number(ref):
    m = re.match(r"([A-Za-z]+)", ref or "")
    if not m:
        return None
    n = 0
    for ch in m.group(1).upper():
        n = n * 26 + ord(ch) - 64
    return n - 1


def column_ref(index):
    s = ""
    n = index + 1
    while n:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


def is_nondetect(text):
    raw = str(text or "").strip()
    if raw.lower() in ("", "nd", "n.d.", "bdl"):
        return True
    if raw.startswith("<"):
        try:
            x = float(raw[1:].strip())
        except ValueError:
            return False
        return math.isfinite(x) and x > 0
    return False


def _cell_value(cell, shared):
    if any(_local(child.tag) == "f" for child in cell):
        return "formula", ""
    t = (cell.get("t") or "").strip()
    v = next((child for child in cell if _local(child.tag) == "v"), None)
    if t == "inlineStr" or (not t and any(_local(child.tag) == "is" for child in cell)):
        is_el = next((child for child in cell if _local(child.tag) == "is"), None)
        return "text", _all_text(is_el)
    raw = (v.text or "").strip() if v is not None else ""
    if t == "s":
        try:
            return "text", shared[int(raw)]
        except (ValueError, IndexError):
            raise ValueError(NOT_XLSX) from None
    if t in ("str", "b", "e", "d"):
        return "text", raw
    if raw == "":
        return "empty", ""
    try:
        float(raw)
    except ValueError:
        return "text", raw
    return "number", raw


def first_sheet_rows(data):
    """Return (sheet_name, rows) for the first sheet. Each cell is {kind, text, ref}."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError(NOT_XLSX)
    try:
        zf = zipfile.ZipFile(io.BytesIO(bytes(data)))
    except (zipfile.BadZipFile, OSError, ValueError):
        raise ValueError(NOT_XLSX) from None
    with zf:
        names = set(zf.namelist())
        wb = _part(zf, names, "xl/workbook.xml")
        if wb is None:
            raise ValueError(NOT_XLSX)
        sheets = [el for el in wb.iter() if _local(el.tag) == "sheet"]
        if not sheets:
            raise ValueError(NOT_XLSX)
        sheet_name = (sheets[0].get("name") or "Sheet1").strip() or "Sheet1"
        rid = _attr(sheets[0], "id")
        target = None
        rels = _part(zf, names, "xl/_rels/workbook.xml.rels")
        if rels is not None:
            for rel in rels.iter():
                if _local(rel.tag) == "Relationship" and rel.get("Id") == rid:
                    target = rel.get("Target")
                    break
        path = None
        if target:
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
            if path.startswith("../") or path not in names:
                path = None
        if path is None:
            path = "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in names else None
        if path is None:
            raise ValueError(NOT_XLSX)
        shared = []
        ss = _part(zf, names, "xl/sharedStrings.xml")
        if ss is not None:
            shared = [_all_text(si) for si in ss.iter() if _local(si.tag) == "si"]
        root = _part(zf, names, path)
        if root is None:
            raise ValueError(NOT_XLSX)
        rows = []
        row_fallback = 0
        for row_el in root.iter():
            if _local(row_el.tag) != "row":
                continue
            row_fallback += 1
            try:
                row_no = int(row_el.get("r") or row_fallback)
            except ValueError:
                row_no = row_fallback
            cells = {}
            next_col = 0
            for cell in row_el:
                if _local(cell.tag) != "c":
                    continue
                ref = cell.get("r") or f"{column_ref(next_col)}{row_no}"
                col = _col_number(ref)
                if col is None:
                    col = next_col
                next_col = col + 1
                kind, text = _cell_value(cell, shared)
                cells[col] = {"kind": kind, "text": text, "ref": f"{column_ref(col)}{row_no}"}
            if not cells or not any(c["kind"] != "empty" or c["text"] != "" for c in cells.values()):
                continue
            last = max(cells)
            rows.append({"row_no": row_no, "cells": [
                cells.get(i, {"kind": "empty", "text": "", "ref": f"{column_ref(i)}{row_no}"})
                for i in range(last + 1)
            ]})
        return sheet_name, rows


def _number_text(value):
    if isinstance(value, (int, float)):
        return str(value)
    s = str(value).strip()
    if not s:
        return None
    try:
        float(s)
    except ValueError:
        return None
    return s


def rows_to_xlsx(sheet_name, rows):
    """Write one small sheet from rows of strings. Numbers become numeric cells."""
    sheet = str(sheet_name or "Sheet1").strip()[:31] or "Sheet1"
    out_rows = []
    for r_idx, row in enumerate(rows, 1):
        cells = []
        for c_idx, value in enumerate(row):
            raw = "" if value is None else str(value)
            text = raw.strip()
            if not text:
                continue
            ref = f"{column_ref(c_idx)}{r_idx}"
            num = _number_text(raw)
            if num is not None:
                cells.append(f'<c r="{ref}"><v>{escape(num)}</v></c>')
            else:
                space = ' xml:space="preserve"' if raw != text else ""
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t{space}>{escape(raw)}</t></is></c>')
        if cells:
            out_rows.append(f'<row r="{r_idx}">' + "".join(cells) + "</row>")
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name={quoteattr(sheet)} sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData>" + "".join(out_rows) + "</sheetData></worksheet>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES)
        zf.writestr("_rels/.rels", _ROOT_RELS)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", _WORKBOOK_RELS)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()
