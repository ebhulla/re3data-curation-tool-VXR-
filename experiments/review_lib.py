"""Shared building blocks for the editor review workbooks (merged names and parent links).

Both workbooks share one look and one routine, so editors learn the task once:
  - a "Start here" sheet with three steps, what each choice means, and a small colored example table;
  - review sheets of about 100 rows; rows of the same group sit together, in alternating light-blue bands;
  - yellow answer columns that are all dropdowns (decision, reason) plus an optional note;
  - "How sure the tool was" stays empty until a decision is chosen (hidden helper column + formula), so it cannot sway the answer;
  - ROR records are hints, "no ROR record found" when there is no match; the Repository ID is a link to the re3data page;
  - everything except the answer cells is locked (no password: Review > Unprotect Sheet); filtering is allowed, so editors can show
    only the rows they have not answered yet.
Developed with AI assistance (Claude); see docs/AUTHORSHIP.md.
"""
import json

import pandas as pd
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.hyperlink import Hyperlink

BLUE, YELLOW, GREEN, RED, GRAY, BAND = "2A78D6", "FFF2B3", "CDEFD5", "F8CFCB", "E6E5E0", "EAF1FB"
thin = Side(style="thin", color="BBBBBB")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
GROUP_TOP = Border(left=thin, right=thin, bottom=thin, top=Side(style="medium", color="2A78D6"))
DECISIONS = ["Accepted", "Rejected", "Not sure"]
WIDTH = [6, 8, 38, 38, 34, 34, 22, 20, 18, 30, 26, 44]      # A..L; M and N are hidden helpers


def load_ror(path="data/ror_matches.jsonl"):
    """name -> the chosen ROR candidate (with its relationships), for names that have a confident match."""
    out = {}
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        hit = [c for c in r["candidates"] if c.get("chosen")]
        if hit:
            out[r["name"]] = hit[0]
    return out


def load_repos(path="data/institutions_clean.csv"):
    """name -> sorted list of the re3data repository IDs that use it."""
    inst = pd.read_csv(path).dropna(subset=["institution_name"])
    return inst.groupby("institution_name").repo_id.apply(lambda s: sorted(set(s))).to_dict()


def ror_text(ror, name):
    h = ror.get(name)
    if not h:
        return "no ROR record found", None
    countries = ", ".join(h.get("countries") or [])
    return (f"{h['ror_name']} ({countries})" if countries else h["ror_name"]), h["ror_id"]


def column_guide(labels, first_desc, second_desc):
    """(column name, what it shows) for every column of a review sheet, for the instruction page."""
    return [("#", "The row number on this sheet."),
            ("Group", "Rows with the same group number belong to the same institution. They sit together in one shaded band."),
            (labels["first"], first_desc),
            (labels["second"], second_desc),
            (f'{labels["ror_first"]}  /  {labels["ror_second"]}',
             "The public Research Organization Registry (ROR) entry for each name, with its country. Click to open it. "
             "It is an automatic guess and can be wrong. 'no ROR record found' means there was no match."),
            ("Repository ID (click to open)", "One re3data repository that lists the first name as an institution. "
                                              "Click the ID to open that repository's page if you want more context."),
            ("Other repositories using this name", "How many more repositories list the first name. Blank means none."),
            ("Your decision  (yellow)", "Pick Accepted, Rejected or Not sure from the list."),
            ("If Rejected, why?  (yellow)", "Pick a reason from the list. Only needed when you chose Rejected."),
            ("Notes (optional)  (yellow)", "Anything you would like to tell us. You can leave it empty."),
            ("How sure the tool was", "Appears by itself after you pick a decision. It is the tool's own estimate, kept hidden "
                                      "until then so it cannot influence your answer.")]


def add_start_sheet(wb, title, steps, meanings, examples, footer, columns=(), layout=()):
    """steps/meanings: lists of text; examples: list of (names text, answer text, 'Accepted'|'Rejected'|'Not sure');
    columns: list of (column name, what it shows); layout: list of short sentences about how the workbook is built."""
    ws = wb.active
    ws.title = "Start here"
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = "1B7A3A"
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 52
    ws.column_dimensions["C"].width = 78
    r = 1
    ws.cell(row=r, column=1, value=title).font = Font(size=22, bold=True, color=BLUE)
    r += 2
    ws.cell(row=r, column=1, value="How to review  (about 20 seconds a row)").font = Font(size=16, bold=True)
    r += 1
    for i, s in enumerate(steps, 1):
        ws.cell(row=r, column=1, value=i).font = Font(size=18, bold=True, color=BLUE)
        c = ws.cell(row=r, column=2, value=s)
        c.font = Font(size=14)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        ws.row_dimensions[r].height = 34
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="What the choices mean").font = Font(size=16, bold=True)
    r += 1
    for m in meanings:
        c = ws.cell(row=r, column=2, value=m)
        c.font = Font(size=14)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        ws.row_dimensions[r].height = 34
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Examples").font = Font(size=16, bold=True)
    r += 1
    fills = {"Accepted": GREEN, "Rejected": RED, "Not sure": GRAY}
    for names, answer, kind in examples:
        a = ws.cell(row=r, column=2, value=names)
        b = ws.cell(row=r, column=3, value=answer)
        for c in (a, b):
            c.font = Font(size=13)
            c.alignment = Alignment(wrap_text=True, vertical="center")
            c.border = BORDER
        b.fill = PatternFill("solid", fgColor=fills[kind])
        b.font = Font(size=13, bold=True)
        ws.row_dimensions[r].height = 36
        r += 1
    if columns:
        r += 1
        ws.cell(row=r, column=1, value="What each column shows").font = Font(size=16, bold=True)
        r += 1
        for name, desc in columns:
            a = ws.cell(row=r, column=2, value=name)
            b = ws.cell(row=r, column=3, value=desc)
            for c in (a, b):
                c.alignment = Alignment(wrap_text=True, vertical="center")
                c.border = BORDER
                c.font = Font(size=12)
            a.font = Font(size=12, bold=True)
            if name.endswith("(yellow)"):
                a.fill = PatternFill("solid", fgColor=YELLOW)
            ws.row_dimensions[r].height = 18 * max(2, 1 + len(desc) // 85)
            r += 1
    if layout:
        r += 1
        ws.cell(row=r, column=1, value="How this workbook is built").font = Font(size=16, bold=True)
        r += 1
        for line in layout:
            c = ws.cell(row=r, column=2, value=line)
            c.font = Font(size=13)
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
            ws.row_dimensions[r].height = 18 * max(2, 1 + len(line) // 120)
            r += 1
    r += 1
    c = ws.cell(row=r, column=1, value=footer)
    c.font = Font(size=14, italic=True)
    return ws


def add_review_sheet(wb, name, heading, intro, rows, labels, reasons, prompt, prev_next=(None, None)):
    """rows: list of dicts with keys group, first, second, conf, key, repo_name (name used for the repository link),
    ror_first, ror_second (names looked up in `labels['ror']`/`labels['repos']`). labels: dict with first, second, ror, repos."""
    ws = wb.create_sheet(name)
    ws.sheet_properties.tabColor = BLUE
    first, last = 6, 5 + len(rows)
    n = len(rows)
    ws.merge_cells("A1:L1")
    ws["A1"] = heading
    ws["A1"].font = Font(size=18, bold=True, color=BLUE)
    ws.merge_cells("A2:L2")
    ws["A2"] = intro
    ws["A2"].font = Font(size=13)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 38
    ws.merge_cells("A3:F3")
    ws["A3"] = f'="Done: "&COUNTA(I{first}:I{last})&" of {n}   ("&ROUND(COUNTA(I{first}:I{last})/{n}*100,0)&"%)"'
    ws["A3"].font = Font(size=15, bold=True, color="1B7A3A")
    back = ws["G3"]
    back.value = "<- Back to instructions"
    back.hyperlink = Hyperlink(ref="G3", location="'Start here'!A1")
    back.font = Font(size=12, color="0B5CAD", underline="single")
    if prev_next[1]:
        nxt = ws["L3"]
        nxt.value = f"Next sheet: {prev_next[1]} ->"
        nxt.hyperlink = Hyperlink(ref="L3", location=f"'{prev_next[1]}'!A1")
        nxt.font = Font(size=12, color="0B5CAD", underline="single")
        nxt.alignment = Alignment(horizontal="right")

    heads = ["#", "Group", labels["first"], labels["second"], labels["ror_first"], labels["ror_second"],
             "Repository ID (click to open)", "Other repositories using this name", "Your decision", "If Rejected, why?", "Notes (optional)",
             "How sure the tool was"]
    for j, (h, w) in enumerate(zip(heads, WIDTH), 1):
        c = ws.cell(row=5, column=j, value=h)
        answer = j in (9, 10, 11)
        c.font = Font(size=13, bold=True, color="000000" if answer else "FFFFFF")
        c.fill = PatternFill("solid", fgColor=YELLOW if answer else BLUE)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = BORDER
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[5].height = 48
    for col, title in (("M", "confidence (hidden)"), ("N", "key (hidden)")):
        ws[f"{col}5"] = title
        ws.column_dimensions[col].hidden = True

    group_no, prev_key, band = 0, object(), False
    for k, row in enumerate(rows):
        r = first + k
        if row["group"] != prev_key:
            group_no += 1
            band = not band
            prev_key = row["group"]
            new_group = True
        else:
            new_group = False
        ws.row_dimensions[r].height = 52
        ws.cell(row=r, column=1, value=k + 1)
        ws.cell(row=r, column=2, value=group_no)
        ws.cell(row=r, column=3, value=row["first"])
        ws.cell(row=r, column=4, value=row["second"])
        for j, nm in ((5, row["first"]), (6, row["second"])):
            text, url = ror_text(labels["ror"], nm)
            c = ws.cell(row=r, column=j, value=text)
            if url:
                c.hyperlink = url
                c.font = Font(size=12, color="0B5CAD", underline="single")
            else:
                c.font = Font(size=12, italic=True, color="777777")
        ids = labels["repos"].get(row["first"], [None])
        c = ws.cell(row=r, column=7, value=ids[0] or "not found")
        if ids[0]:
            c.hyperlink = f"https://www.re3data.org/repository/{ids[0]}"
            c.font = Font(size=12, color="0B5CAD", underline="single")
        ws.cell(row=r, column=8, value=(len(ids) - 1) or None)        # blank when there are no other repositories
        ws.cell(row=r, column=12, value=f'=IF(I{r}="","",M{r})')
        ws.cell(row=r, column=13, value=row["conf"])
        ws.cell(row=r, column=14, value=row["key"])
        for j in range(1, 13):
            c = ws.cell(row=r, column=j)
            c.border = GROUP_TOP if new_group else BORDER
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center" if j in (1, 2, 8) else "left")
            if j in (1, 2, 3, 4, 8, 9, 10, 11, 12):
                c.font = Font(size=13 if j in (3, 4) else 12, bold=j in (3, 4))
            if j in (9, 10, 11):
                c.fill = PatternFill("solid", fgColor=YELLOW)
                c.protection = Protection(locked=False)
            elif band:
                c.fill = PatternFill("solid", fgColor=BAND)

    dv1 = DataValidation(type="list", formula1='"' + ",".join(DECISIONS) + '"', allow_blank=True, showErrorMessage=True,
                         errorTitle="Please pick from the list", error="Choose Accepted, Rejected or Not sure from the list.",
                         showInputMessage=True, promptTitle="Your decision", prompt=prompt)
    dv2 = DataValidation(type="list", formula1='"' + ",".join(reasons) + '"', allow_blank=True, showErrorMessage=True,
                         errorTitle="Please pick from the list", error="Choose a reason from the list.",
                         showInputMessage=True, promptTitle="Why?", prompt="Only needed if you chose Rejected.")
    ws.add_data_validation(dv1)
    ws.add_data_validation(dv2)
    dv1.add(f"I{first}:I{last}")
    dv2.add(f"J{first}:J{last}")
    rng = f"I{first}:I{last}"
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'$I{first}="Accepted"'], fill=PatternFill("solid", bgColor=GREEN)))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'$I{first}="Rejected"'], fill=PatternFill("solid", bgColor=RED)))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'$I{first}="Not sure"'], fill=PatternFill("solid", bgColor=GRAY)))
    ws.conditional_formatting.add(f"J{first}:J{last}", FormulaRule(formula=[f'$I{first}<>"Rejected"'], fill=PatternFill("solid", bgColor=GRAY)))
    ws.freeze_panes = f"E{first}"
    ws.sheet_view.zoomScale = 110
    ws.auto_filter.ref = f"A5:L{last}"                # lets editors filter, e.g. to show only unanswered rows
    ws.protection.sheet = True                         # no password: Review > Unprotect Sheet
    ws.protection.autoFilter = False                   # allow filtering on the protected sheet
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws
