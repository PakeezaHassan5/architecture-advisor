"""Convert docs/AI_CICD_Automation_Report.md into a styled Word document.

Usage: python docs/build_report_docx.py
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

DOCS = Path(__file__).resolve().parent
SRC = DOCS / "AI_CICD_Automation_Report.md"
OUT = DOCS / "AI_CICD_Automation_Report.docx"

ESPRESSO = RGBColor(0x33, 0x20, 0x14)
BROWN = RGBColor(0x86, 0x56, 0x34)
COPPER_HEX = "B27848"
OAT_HEX = "F4ECE1"


def shade(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def add_inline(par, text, size=None, color=None):
    """Render **bold** and `code` spans."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = par.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = par.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.color.rgb = BROWN
        else:
            run = par.add_run(part)
        if size:
            run.font.size = size
        if color:
            run.font.color.rgb = color


def table_block(doc, rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [r for r in cells if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
    header, body = cells[0], cells[1:]
    image_table = any(re.search(r"!\[.*\]\(.*\)", c) for r in body for c in r)
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        cell = t.rows[0].cells[j]
        cell.text = ""
        add_inline(cell.paragraphs[0], h, Pt(9.5), RGBColor(0xFF, 0xFA, 0xF4))
        cell.paragraphs[0].runs and setattr(cell.paragraphs[0].runs[0], "bold", True)
        shade(cell, COPPER_HEX if not image_table else "865634")
    width_cm = 16.0 / len(header)
    for i, row in enumerate(body, start=1):
        for j in range(len(header)):
            val = row[j] if j < len(row) else ""
            cell = t.rows[i].cells[j]
            cell.text = ""
            m = re.search(r"!\[(.*?)\]\((.*?)\)", val)
            if m:
                img = DOCS / m.group(2)
                if img.is_file():
                    cell.paragraphs[0].add_run().add_picture(str(img), width=Cm(width_cm - 0.4))
                    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                add_inline(cell.paragraphs[0], val, Pt(9.5))
            if i % 2 == 0 and not image_table:
                shade(cell, OAT_HEX)
    doc.add_paragraph()


def main() -> None:
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    for lvl, size in ((1, 20), (2, 15), (3, 12.5)):
        st = doc.styles[f"Heading {lvl}"]
        st.font.name = "Georgia"
        st.font.size = Pt(size)
        st.font.color.rgb = ESPRESSO if lvl < 3 else BROWN

    lines = SRC.read_text(encoding="utf-8").splitlines()
    i = 0
    first_h1 = True
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.4)
            run = p.add_run("\n".join(code))
            run.font.name = "Consolas"
            run.font.size = Pt(8.5)
            run.font.color.rgb = ESPRESSO
            pf = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:fill"), OAT_HEX)
            pf.append(shd)
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            table_block(doc, rows)
            continue
        elif line.startswith("# "):
            h = doc.add_heading(line[2:], level=0 if first_h1 else 1)
            if first_h1:
                for r in h.runs:
                    r.font.color.rgb = ESPRESSO
                    r.font.name = "Georgia"
                first_h1 = False
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=1)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=2)
        elif re.match(r"^\s*[*-] ", line):
            indent = len(line) - len(line.lstrip())
            p = doc.add_paragraph(style="List Bullet 2" if indent >= 2 else "List Bullet")
            add_inline(p, line.strip()[2:])
        elif re.match(r"^\d+\. ", line):
            p = doc.add_paragraph(style="List Number")
            add_inline(p, re.sub(r"^\d+\. ", "", line))
        elif line.strip() in ("---", ""):
            pass
        else:
            p = doc.add_paragraph()
            add_inline(p, line)
        i += 1

    doc.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
