"""A small, deterministic .xlsx writer (standard library only).

write(path, sheets) where sheets is a list of dicts:
  {"name": str, "columns": [(header, width, group)], "rows": [[str|int, ...]], "freeze": bool}
group 0 is a plain header, 1 a shaded one (used to set off a block of columns). Every cell wraps and sits at the
top; the first row and first four columns are frozen; the first row is bold and filtered. The same input gives the same bytes, so the file can be
committed and checked in CI.
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

STAMP = (2026, 1, 1, 0, 0, 0)


def col(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def cell(ref: str, v, style: int) -> str:
    if isinstance(v, int) and not isinstance(v, bool):
        return f'<c r="{ref}" s="{style}"><v>{v}</v></c>'
    if v in (None, ""):
        return f'<c r="{ref}" s="{style}"/>'
    t = escape(str(v)).replace("\n", "&#10;")
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{t}</t></is></c>'


# Style ids: 0 default, 1 body (wrap, top), 2 header, 3 shaded header, 4 body in the shaded block, 5 title text
STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="13"/><name val="Calibri"/></font></fonts>
<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F3A5F"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FF6B4E16"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFFBF6EA"/></patternFill></fill></fills>
<borders count="2"><border/><border><bottom style="thin"><color rgb="FFD0D0D0"/></bottom></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="6">
<xf borderId="0" fillId="0" fontId="0" numFmtId="0" xfId="0"/>
<xf fillId="0" fontId="0" numFmtId="0" borderId="1" applyBorder="1" applyAlignment="1" xfId="0"><alignment vertical="top" wrapText="1"/></xf>
<xf borderId="0" numFmtId="0" fontId="1" fillId="2" applyFont="1" applyFill="1" applyAlignment="1" xfId="0"><alignment vertical="center" wrapText="1"/></xf>
<xf borderId="0" numFmtId="0" fontId="1" fillId="3" applyFont="1" applyFill="1" applyAlignment="1" xfId="0"><alignment vertical="center" wrapText="1"/></xf>
<xf fontId="0" numFmtId="0" fillId="4" borderId="1" applyFill="1" applyBorder="1" applyAlignment="1" xfId="0"><alignment vertical="top" wrapText="1"/></xf>
<xf borderId="0" fillId="0" numFmtId="0" fontId="2" applyFont="1" xfId="0"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def sheet_xml(s: dict) -> str:
    cols = s["columns"]
    widths = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, (_, w, _) in enumerate(cols))
    body_style = [4 if g else 1 for _, _, g in cols]
    rows = [f'<row r="1" ht="32" customHeight="1">' + "".join(cell(f"{col(i)}1", h, 3 if g else 2) for i, (h, _, g) in enumerate(cols)) + "</row>"]
    for r, vals in enumerate(s["rows"], start=2):
        rows.append(f'<row r="{r}">' + "".join(cell(f"{col(i)}{r}", v, body_style[i]) for i, v in enumerate(vals)) + "</row>")
    last = f"{col(len(cols) - 1)}{len(s['rows']) + 1}"
    pane = ('<sheetViews><sheetView workbookViewId="0"><pane xSplit="4" ySplit="1" topLeftCell="E2" activePane="bottomRight" state="frozen"/>'
            '</sheetView></sheetViews>') if s.get("freeze") else '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'
    flt = f'<autoFilter ref="A1:{last}"/>' if s.get("freeze") else ""
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'{pane}<cols>{widths}</cols><sheetData>{"".join(rows)}</sheetData>{flt}</worksheet>')


def write(path: Path, sheets: list[dict]) -> None:
    n = len(sheets)
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(n))
            + "</Types>",
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            "<sheets>" + "".join(f'<sheet name="{escape(s["name"])}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, s in enumerate(sheets)) + "</sheets>"
            + ("<definedNames>" + "".join(f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">\'{escape(s["name"])}\'!$A$1:${col(len(s["columns"]) - 1)}${len(s["rows"]) + 1}</definedName>'
                                          for i, s in enumerate(sheets) if s.get("freeze")) + "</definedNames>" if any(s.get("freeze") for s in sheets) else "")
            + "</workbook>",
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(n))
            + f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>",
        "xl/styles.xml": STYLES,
    }
    for i, s in enumerate(sheets):
        files[f"xl/worksheets/sheet{i + 1}.xml"] = sheet_xml(s)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
