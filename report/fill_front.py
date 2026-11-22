"""Fill the college's four front-matter templates for the EdgeAI project.

Only text changes: every template keeps its own fonts, sizes, logo and layout.
"Major Project Phase-I" becomes "EdgeAI Project"; plural student wording becomes
singular, since this is a one-student project.

Run: uv run --with python-docx python report/fill_front.py <templates dir> <out dir>
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import docx

TITLE = ("EdgeQuant: Adaptive and Resource-Aware Edge Intelligence for "
         "Quantitative Research and Financial Decision Support")
NAME, USN = "Swapnil Kashinath Kodliwadmath", "ENG23CS0665"
GUIDE = "Prof. Abhishek Kumar Pandey"
YEAR = "2026-2027"

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)


def rewrite(p, segments):
    """Replace a paragraph's text with (text, bold) segments, keeping its first run's format."""
    proto = copy.deepcopy(p.runs[0]._r) if p.runs else None
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    for text, bold in segments:
        run = p.add_run(text)
        if proto is not None and proto.rPr is not None:
            run._r.insert(0, copy.deepcopy(proto.rPr))
        run.bold = bold


def set_props(d, title):
    """Document properties: the student as author, no tool stamps."""
    cp = d.core_properties
    cp.author = cp.last_modified_by = "Swapnil Kashinath Kodliwadmath"
    cp.title, cp.subject, cp.comments, cp.keywords, cp.category = title, "EdgeAI Project", "", "", ""


def drop(p):
    p._p.getparent().remove(p._p)


def set_cell(cell, lines):
    """Write lines into a table cell, one paragraph each, keeping the first paragraph's format."""
    paras = cell.paragraphs
    first = paras[0]
    for extra in paras[1:]:
        drop(extra)
    rewrite(first, [(lines[0], None)])
    for line in lines[1:]:
        newp = copy.deepcopy(first._p)
        first._p.addnext(newp)
        first = docx.text.paragraph.Paragraph(newp, cell)
        rewrite(first, [(line, None)])


# 1. Cover page ---------------------------------------------------------------
d = docx.Document(SRC / "1. Cover page.docx")
P = d.paragraphs
rewrite(P[6], [("EdgeAI Project Report", True)])
rewrite(P[8], [(TITLE, True)])
rewrite(P[12], [(f"{NAME} - {USN}", True)])
rewrite(P[21], [(GUIDE, True)])
rewrite(P[22], [("Department of Computer Science and Engineering", True)])
rewrite(P[30], [(f"({YEAR})", True)])
for p in (P[13], P[14], P[15], P[16], P[23], P[24], P[25],  # extra students, note, co-guide
          P[18], P[31]):  # a spacer and the trailing empty line
    drop(p)
# The template ends with a section break after the year, which leaves an empty second
# section (a blank page) in a standalone cover file. Make that section the final one.
from docx.oxml.ns import qn  # noqa: E402

year_ppr = P[30]._p.pPr
inner = year_ppr.find(qn("w:sectPr")) if year_ppr is not None else None
if inner is not None:
    body = d.element.body
    body.replace(body.find(qn("w:sectPr")), inner)
set_props(d, TITLE)
d.save(OUT / "1. Cover page - EdgeAI Project.docx")

# 2. Certificate --------------------------------------------------------------
d = docx.Document(SRC / "2. CERTIFICATE.docx")
rewrite(d.paragraphs[7], [
    ("This is to certify that the EdgeAI Project work titled ", None),
    (f"“{TITLE}”", True),
    (" is carried out by ", None),
    (f"{NAME} ({USN})", True),
    (", a bonafide student of the seventh semester of Bachelor of Technology in Computer Science and "
     "Engineering at the School of Engineering, Dayananda Sagar University, Bangalore in partial fulfillment "
     f"for the award of degree in Bachelor of Technology in Computer Science and Engineering, during the year {YEAR}.",
     None),
])
cell = d.tables[0].rows[0].cells[0]
rewrite(cell.paragraphs[0], [(GUIDE, True)])
for i in (13, 12, 11):  # three of the seven spacer lines: the examiner list spilled onto a second page
    drop(d.paragraphs[i])
set_props(d, TITLE)
d.save(OUT / "2. CERTIFICATE - EdgeAI Project.docx")

# 3. Declaration --------------------------------------------------------------
d = docx.Document(SRC / "3. DECLARATION.docx")
drop(d.paragraphs[0])  # stray "<"
rewrite(d.paragraphs[1], [
    ("I, ", None),
    (f"{NAME} ({USN})", True),
    (", a student of the seventh semester B. Tech in Computer Science and Engineering, at School of "
     "Engineering, Dayananda Sagar University, hereby declare that the EdgeAI Project titled ", None),
    (f"“{TITLE}”", True),
    (" has been carried out by me and submitted in partial fulfilment for the award of degree in Bachelor "
     f"of Technology in Computer Science and Engineering during the academic year {YEAR}.", None),
])
t = d.tables[0]
set_cell(t.rows[1].cells[0], [f"Name: {NAME}", f"USN: {USN}"])
for row in list(t.rows)[2:5]:  # Name2..Name4
    row._tr.getparent().remove(row._tr)
set_props(d, TITLE)
d.save(OUT / "3. DECLARATION - EdgeAI Project.docx")

# 4. Acknowledgement ----------------------------------------------------------
d = docx.Document(SRC / "4. ACKNOWLEDGEMENT.docx")
P = d.paragraphs
rewrite(P[2], [("It is a great pleasure for me to acknowledge the assistance and support of many individuals "
                "who have been responsible for the successful completion of this project work.", None)])
rewrite(P[3], [("First, I take this opportunity to express my sincere gratitude to School of Engineering & "
                "Technology, Dayananda Sagar University for providing me with a great opportunity to pursue my "
                "Bachelor’s degree in this institution.", None)])
rewrite(P[4], [("I would like to thank ", None),
               ("Dr. Udaya Kumar Reddy K R, Dean, School of Engineering & Technology, Dayananda Sagar University", True),
               (" for his constant encouragement and expert advice.", None)])
rewrite(P[5], [("It is a matter of immense pleasure to express my sincere thanks to ", None),
               ("Dr. Girisha G S, Department Chairman, Computer Science and Engineering, Dayananda Sagar University", True),
               (", for providing right academic guidance that made my task possible.", None)])
rewrite(P[7], [("I would like to thank my guide ", None), (GUIDE, True),
               (", Dept. of Computer Science and Engineering, Dayananda Sagar University, for sparing valuable time "
                "to extend help in every step of my project work, which paved the way for smooth progress and "
                "fruitful culmination of the project.", None)])
rewrite(P[9], [("I would like to thank my ", None),
               ("Project Coordinators Dr. Sivananda Lahari Reddy, Dr. Kumar Dilip and Dr. Naresh P", True),
               (" as well as all the staff members of Computer Science and Engineering for their support.", None)])
rewrite(P[10], [("I am also grateful to my family and friends who provided me with every requirement throughout "
                 "the course.", None)])
rewrite(P[11], [("I would like to thank one and all who directly or indirectly helped me in the project work.", None)])
set_props(d, TITLE)
d.save(OUT / "4. ACKNOWLEDGEMENT - EdgeAI Project.docx")
print("wrote", sorted(p.name for p in OUT.glob("*.docx")))
