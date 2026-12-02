"""Build the editor review workbook (Excel) for the names the tool MERGED. Run from the repo root:

    python experiments/review_workbook.py [batch_size]          # default 100 rows per sheet

Output: review/institution_merges_review.xlsx
  - "Start here"   how to review, with three worked examples
  - "Batch 1".."Batch N"   one sheet per batch of rows, in RANDOM order (seed 7), so a partly finished review is still an unbiased sample
  - "Dropped merges"   an extra sheet: merges an EARLIER ruleset made (git ref OLD_REF below) that the current rules no longer make.
                       Same question for the editors; 'Accepted' there means the current rules lost a correct match.

Design choices (agreed with Ekam, 2026-12-02):
  - Every answer is a dropdown, so editors never have to type: "Your decision" (Accepted / Rejected / Not sure) and, only if Rejected,
    "If Rejected, why?" (Different institution / One is part of the other / Other). "Notes" is optional free text.
  - "How sure the tool was" stays EMPTY until the editor has chosen a decision, so it cannot sway the choice (anchoring).
    The value lives in a hidden column; a formula shows it once the decision cell is filled.
  - ROR records are hints only (they are automatic guesses). A name with no match says "no ROR record found".
  - Everything except the three answer columns is locked (no password: Review > Unprotect Sheet) so nothing is changed by accident.

The row order and the hidden confidence are saved in the file, so the returned workbook can be scored (see docs/workflow_design.md).
Developed with AI assistance (Claude); see docs/AUTHORSHIP.md.
"""
import datetime
import io
import json
import os
import random
import subprocess
import sys

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.worksheet.datavalidation import DataValidation
from rapidfuzz import fuzz

sys.path.insert(0, os.getcwd())
from decider import norm  # noqa: E402

BATCH = int(sys.argv[1]) if len(sys.argv) > 1 else 100
SEED = 7
TABLE, ROR, INST = "data/normalized_names.csv", "data/ror_matches.jsonl", "data/institutions_clean.csv"
OUT = "review/institution_merges_review.xlsx"
os.makedirs("review", exist_ok=True)

BLUE, YELLOW, GREEN, RED, GRAY = "2A78D6", "FFF2B3", "CDEFD5", "F8CFCB", "E6E5E0"
thin = Side(style="thin", color="BBBBBB")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)

# ---------------------------------------------------------------- data
table = pd.read_csv(TABLE)
inst = pd.read_csv(INST).dropna(subset=["institution_name"])
repos = inst.groupby("institution_name").repo_id.apply(lambda s: sorted(set(s))).to_dict()
ror = {}
for line in open(ROR, encoding="utf-8"):
    r = json.loads(line)
    hit = [c for c in r["candidates"] if c.get("chosen")]
    if hit:
        ror[r["name"]] = hit[0]


def ror_cell(name):
    h = ror.get(name)
    if not h:
        return "no ROR record found", None
    countries = ", ".join(h.get("countries") or [])
    return f"{h['ror_name']} ({countries})" if countries else h["ror_name"], h["ror_id"]


def confidence(a, b):
    """('High'|'Medium'|'Low', plain reason). A heuristic from simple checks, NOT a probability."""
    ha, hb = ror.get(a), ror.get(b)
    na, nb = norm(a), norm(b)
    wa, wb = set(na.split()), set(nb.split())
    da, db = wa - wb, wb - wa
    if ha and hb and ha["ror_id"] != hb["ror_id"]:
        return "Low", "the two names match different ROR records"
    if na != nb and (na.startswith(nb) or nb.startswith(na)):
        return "Low", "one name contains the other"
    if len(da) == 1 and len(db) == 1 and fuzz.ratio(next(iter(da)), next(iter(db))) < 75:
        return "Low", "the names differ by one word"
    if ha and hb:
        return "High", "both names match the same ROR record"
    return "Medium", "there is no ROR record to compare"


merged = table[table.name != table.canonical_name][["name", "canonical_name", "cluster_id"]].values.tolist()
random.Random(SEED).shuffle(merged)
batches = [merged[i:i + BATCH] for i in range(0, len(merged), BATCH)]

# Merges the OLDER rules made (first normalized table, before the decider fixes) that the current rules no longer make.
# Editors judge them with the same question ("same institution?"); 'Accepted' here means the new rules lost a good match.
OLD_REF = "c39b23f"
old_csv = subprocess.run(["git", "show", f"{OLD_REF}:{TABLE}"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
old = pd.read_csv(io.StringIO(old_csv))
root_new = dict(zip(table.name, table.cluster_id))
dropped = [[r.name, r.canonical_name, r.cluster_id] for r in old.itertuples()
           if r.name != r.canonical_name and root_new.get(r.name) != root_new.get(r.canonical_name)]
random.Random(SEED).shuffle(dropped)

INTRO = ("For each row: read the two names, then pick Accepted, Rejected or Not sure in the yellow column. "
         "If Rejected, pick a reason. Click a link for more context. You may stop at any time.")
INTRO_DROPPED = ("An EARLIER version of the tool grouped these names together; the newer version no longer does. "
                 "Same question as before: are the two names the same institution? Pick Accepted, Rejected or Not sure. "
                 "If Rejected, pick a reason. You may stop at any time.")
sheets = [(f"Batch {b}", f"Batch {b} of {len(batches)}: did the tool group these names correctly?", INTRO, rows)
          for b, rows in enumerate(batches, 1)]
sheets.append(("Dropped merges", f"Extra sheet ({len(dropped)} rows): names an earlier version of the tool grouped, the newer one does not",
               INTRO_DROPPED, dropped))

# ---------------------------------------------------------------- workbook
wb = Workbook()
start = wb.active
start.title = "Start here"
lines = [
    ("Checking the tool's work: institution names", "title"),
    ("The tool grouped some spellings of institution names together. Your job is to say, row by row, whether it was right.", "text"),
    ("", "text"),
    ("How to do it (about 20 seconds a row)", "head"),
    ("1.  Read the two names in the blue columns: 'Name in re3data' and 'The tool grouped it with'.", "text"),
    ("2.  If you want more context, click the ROR links or 'Open repository page'. The ROR links are only a helpful guess and can be wrong.", "text"),
    ("3.  In the yellow column 'Your decision', click the cell and choose  Accepted,  Rejected  or  Not sure  from the list.", "text"),
    ("4.  Only if you chose Rejected, choose a reason in the next yellow column.", "text"),
    ("5.  Nothing else needs typing. You can stop at any time and send the file back; unfinished sheets are fine.", "text"),
    ("", "text"),
    ("What the three choices mean", "head"),
    ("Accepted: the two names are the SAME institution (different spelling, abbreviation, translation or typo).", "text"),
    ("Rejected: the tool was wrong. Say why: they are different institutions, or one is only a part of the other.", "text"),
    ("Not sure: you cannot tell from what is shown. A short note is welcome but not required.", "text"),
    ("", "text"),
    ("Three examples", "head"),
    ("'Universität Heidelberg'  and  'University Heidelberg'   ->   Accepted (same university, spelled in two languages)", "text"),
    ("'Cornell University Library'  and  'Cornell University'   ->   Rejected, reason: One is part of the other", "text"),
    ("'Ohio State University'  and  'Iowa State University'   ->   Rejected, reason: Different institution", "text"),
    ("", "text"),
    ("A note on 'How sure the tool was': it appears by itself after you choose, so it never influences your decision.", "text"),
    ("Thank you. Your decisions show how well the tool works and help us improve it.", "text"),
]
for i, (t, kind) in enumerate(lines, 1):
    c = start.cell(row=i, column=1, value=t)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    c.font = Font(size=20 if kind == "title" else 15 if kind == "head" else 13, bold=kind in ("title", "head"),
                  color=BLUE if kind != "text" else "000000")
start.column_dimensions["A"].width = 120
start.sheet_view.showGridLines = False

HEAD = ["#", "Name in re3data", "The tool grouped it with", "ROR record for the first name", "ROR record for the second name",
        "Repository page", "More repositories using the first name", "Your decision", "If Rejected, why?", "Notes (optional)",
        "How sure the tool was"]
WIDTH = [6, 38, 38, 34, 34, 22, 16, 20, 30, 28, 42]
DECISIONS = '"Accepted,Rejected,Not sure"'
WHY = '"Different institution,One is part of the other,Other"'

for sheet_name, heading, intro, rows in sheets:
    ws = wb.create_sheet(sheet_name)
    first, last = 6, 5 + len(rows)
    ws.merge_cells("A1:K1")
    ws["A1"] = heading
    ws["A1"].font = Font(size=18, bold=True, color=BLUE)
    ws.merge_cells("A2:K2")
    ws["A2"] = intro
    ws["A2"].font = Font(size=13)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 40
    ws.merge_cells("A3:K3")
    ws["A3"] = f'="Done: "&COUNTA(H{first}:H{last})&" of {len(rows)}"'
    ws["A3"].font = Font(size=15, bold=True, color="1B7A3A")
    for j, (h, w) in enumerate(zip(HEAD, WIDTH), 1):
        c = ws.cell(row=5, column=j, value=h)
        c.font = Font(size=13, bold=True, color="000000" if j in (8, 9, 10) else "FFFFFF")
        c.fill = PatternFill("solid", fgColor=YELLOW if j in (8, 9, 10) else BLUE)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = BORDER
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[5].height = 48
    # hidden helper columns: the tool's confidence (shown only after a decision) and the batch key
    ws.column_dimensions["L"].hidden = True
    ws.column_dimensions["M"].hidden = True
    ws.cell(row=5, column=12, value="confidence (hidden)")
    ws.cell(row=5, column=13, value="cluster_id (hidden)")

    for k, (name, canon, cid) in enumerate(rows):
        r = first + k
        ws.row_dimensions[r].height = 50
        vals = [k + 1, name, canon]
        for j, v in enumerate(vals, 1):
            ws.cell(row=r, column=j, value=v)
        for j, nm in ((4, name), (5, canon)):
            text, url = ror_cell(nm)
            c = ws.cell(row=r, column=j, value=text)
            if url:
                c.hyperlink = url
                c.font = Font(size=12, color="0B5CAD", underline="single")
            else:
                c.font = Font(size=12, italic=True, color="777777")
        rid = repos.get(name, [None])
        c = ws.cell(row=r, column=6, value="Open repository page")
        if rid[0]:
            c.hyperlink = f"https://www.re3data.org/repository/{rid[0]}"
            c.font = Font(size=12, color="0B5CAD", underline="single")
        ws.cell(row=r, column=7, value=max(len(rid) - 1, 0))
        level, reason = confidence(name, canon)
        ws.cell(row=r, column=12, value=f"{level}: {reason}")
        ws.cell(row=r, column=11, value=f'=IF(H{r}="","",L{r})')
        ws.cell(row=r, column=13, value=cid)
        for j in range(1, 12):
            c = ws.cell(row=r, column=j)
            c.border = BORDER
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center" if j in (1, 7) else "left")
            if c.font.color is None or j in (1, 2, 3, 7, 8, 9, 10, 11):
                c.font = Font(size=13 if j in (2, 3) else 12, bold=j in (2, 3))
            if j in (8, 9, 10):
                c.fill = PatternFill("solid", fgColor=YELLOW)
                c.protection = Protection(locked=False)

    dv1 = DataValidation(type="list", formula1=DECISIONS, allow_blank=True, showErrorMessage=True,
                         errorTitle="Please pick from the list", error="Choose Accepted, Rejected or Not sure from the list.")
    dv2 = DataValidation(type="list", formula1=WHY, allow_blank=True, showErrorMessage=True,
                         errorTitle="Please pick from the list", error="Choose a reason from the list.")
    ws.add_data_validation(dv1)
    ws.add_data_validation(dv2)
    dv1.add(f"H{first}:H{last}")
    dv2.add(f"I{first}:I{last}")
    ws.conditional_formatting.add(f"H{first}:H{last}", FormulaRule(formula=[f'$H{first}="Accepted"'], fill=PatternFill("solid", bgColor=GREEN)))
    ws.conditional_formatting.add(f"H{first}:H{last}", FormulaRule(formula=[f'$H{first}="Rejected"'], fill=PatternFill("solid", bgColor=RED)))
    ws.conditional_formatting.add(f"H{first}:H{last}", FormulaRule(formula=[f'$H{first}="Not sure"'], fill=PatternFill("solid", bgColor=GRAY)))
    ws.conditional_formatting.add(f"I{first}:I{last}", FormulaRule(formula=[f'$H{first}<>"Rejected"'], fill=PatternFill("solid", bgColor=GRAY)))
    ws.freeze_panes = f"C{first}"
    ws.protection.sheet = True                      # no password: Review > Unprotect Sheet
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

info = wb.create_sheet("_info")
info.append(["generated", datetime.datetime.now().isoformat(timespec="seconds")])
info.append(["source table", TABLE])
info.append(["merged names", len(merged)])
info.append(["dropped merges (older ruleset, git ref)", f"{len(dropped)} from {OLD_REF}"])
info.append(["batch size", BATCH])
info.append(["random seed", SEED])
info.sheet_state = "hidden"
wb.save(OUT)
print(f"wrote {OUT}: {len(merged)} merged names in {len(batches)} sheets of up to {BATCH} rows (random order, seed {SEED}) "
      f"+ 1 extra sheet with {len(dropped)} merges the older rules made")
