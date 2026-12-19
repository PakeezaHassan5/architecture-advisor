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

BLACK = RGBColor(0, 0, 0)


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
            run.font.color.rgb = BLACK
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
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        cell = t.rows[0].cells[j]
        cell.text = ""
        add_inline(cell.paragraphs[0], h, Pt(9.5))
        for run in cell.paragraphs[0].runs:
            run.bold = True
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
    doc.add_paragraph()


def main() -> None:
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = BLACK
    for lvl, size in ((1, 20), (2, 15), (3, 12.5)):
        st = doc.styles[f"Heading {lvl}"]
        st.font.name = "Georgia"
        st.font.size = Pt(size)
        st.font.color.rgb = BLACK

    lines = SRC.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("# "):
        raise ValueError("The report must begin with a level-one title.")
    body_start = next(
        (i for i, line in enumerate(lines) if line.startswith("## 1. ")),
        None,
    )
    if body_start is None:
        raise ValueError("The report is missing its first numbered section.")

    cover_title = lines[0][2:].strip()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(72)
    title.paragraph_format.space_after = Pt(30)
    run = title.add_run(cover_title)
    run.bold = True
    run.font.name = "Georgia"
    run.font.size = Pt(22)
    run.font.color.rgb = BLACK

    for line in lines[1:body_start]:
        if not line.strip() or line.strip() == "---":
            continue
        text = line.strip()
        if text.startswith("- "):
            text = text[2:]
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_inline(p, text)
        if text.startswith("**COMSATS University Islamabad**"):
            for run in p.runs:
                run.bold = True
                run.font.size = Pt(14)

    doc.add_page_break()

    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Page ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)

    i = 0
    while i < len(lines[body_start:]):
        line = lines[body_start + i]
        if line.startswith("```"):
            i += 1
            code = []
            while body_start + i < len(lines) and not lines[body_start + i].startswith("```"):
                code.append(lines[body_start + i])
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.4)
            run = p.add_run("\n".join(code))
            run.font.name = "Consolas"
            run.font.size = Pt(8.5)
            run.font.color.rgb = BLACK
        elif line.startswith("|"):
            rows = []
            while body_start + i < len(lines) and lines[body_start + i].startswith("|"):
                rows.append(lines[body_start + i])
                i += 1
            table_block(doc, rows)
            continue
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=1)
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
