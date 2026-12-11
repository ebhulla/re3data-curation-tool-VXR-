"""Build the editor review workbook (Excel) for the names the tool MERGED. Run from the repo root:

    python experiments/review_workbook.py [rows_per_sheet]          # default about 100 rows per sheet

Output: review/institution_merges_review.xlsx
  - "Start here"   three steps, what each choice means, three colored examples
  - "Batch 1".."Batch N"   about 100 rows each. One row per merged spelling (compared with its group's main name). Rows of the same
                           institution sit TOGETHER in a shaded band; whole groups are dealt to sheets in random order (seed 7),
                           so a partly finished review is still an unbiased sample of groups.
  - "Dropped merges"   merges an EARLIER ruleset made (git ref OLD_REF) that the current rules no longer make. Same question for the
                       editors; 'Accepted' there means the current rules lost a correct match.
Look and behavior are shared with the parent-links workbook (experiments/review_lib.py).
Developed with AI assistance (Claude); see docs/AUTHORSHIP.md.
"""
import datetime
import io
import math
import os
import random
import subprocess
import sys

import pandas as pd
from openpyxl import Workbook
from rapidfuzz import fuzz

sys.path.insert(0, os.getcwd())
from decider import norm  # noqa: E402
from experiments.review_lib import add_review_sheet, add_start_sheet, column_guide, load_repos, load_ror  # noqa: E402

BATCH = int(sys.argv[1]) if len(sys.argv) > 1 else 100
SEED = 7
TABLE = "data/normalized_names.csv"
OLD_REF = "c39b23f"       # the first normalized table, made before the decider fixes
OUT = "review/institution_merges_review.xlsx"
os.makedirs("review", exist_ok=True)

table = pd.read_csv(TABLE)
ror = load_ror()
repos = load_repos()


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


def row_dict(name, canon, key):
    level, reason = confidence(name, canon)
    return {"group": key, "first": name, "second": canon, "conf": f"{level}: {reason}", "key": key}


def deal(groups):
    """Deal whole groups (lists of rows) to sheets of about equal size, never splitting a group."""
    total = sum(len(g) for g in groups)
    n_sheets = max(1, math.ceil(total / BATCH))
    target = math.ceil(total / n_sheets)
    sheets, cur = [], []
    for g in groups:
        cur.extend(g)
        if len(cur) >= target and len(sheets) < n_sheets - 1:
            sheets.append(cur)
            cur = []
    if cur:
        sheets.append(cur)
    return sheets


# groups of merged spellings: one group per cluster, in random order
by_cluster = {}
for r in table[table.name != table.canonical_name].itertuples():
    by_cluster.setdefault(r.cluster_id, []).append(row_dict(r.name, r.canonical_name, r.cluster_id))
groups = list(by_cluster.values())
random.Random(SEED).shuffle(groups)
sheets = deal(groups)

# merges the older rules made that the current rules do not
old = pd.read_csv(io.StringIO(subprocess.run(["git", "show", f"{OLD_REF}:{TABLE}"], capture_output=True, text=True,
                                             encoding="utf-8", check=True).stdout))
new_root = dict(zip(table.name, table.cluster_id))
dropped_groups = {}
for r in old.itertuples():
    if r.name != r.canonical_name and new_root.get(r.name) != new_root.get(r.canonical_name):
        dropped_groups.setdefault(r.canonical_name, []).append(row_dict(r.name, r.canonical_name, r.canonical_name))
dropped_list = list(dropped_groups.values())
random.Random(SEED).shuffle(dropped_list)
dropped = [row for g in dropped_list for row in g]

LABELS = {"first": "Name in re3data", "second": "The tool grouped it with", "ror_first": "ROR record for the first name",
          "ror_second": "ROR record for the second name", "ror": ror, "repos": repos}
n_main = sum(len(s) for s in sheets)
LAYOUT = [f"Sheets: this page, then Batch 1 to Batch {len(sheets)} (about {n_main // len(sheets)} rows each, {n_main} rows in all), "
          f"then 'Dropped merges' ({len(dropped)} rows: names an earlier version of the tool grouped, the newer one does not).",
          "Each row compares ONE spelling with the main name of its group (the spelling most repositories use). "
          f"The {n_main} rows come from {len(groups)} groups of spellings.",
          "Rows of the same institution sit together in a shaded band. Groups are shuffled randomly across the sheets, "
          "so a partly finished review is still a fair sample.",
          "Only the yellow cells can be changed; the rest is locked so nothing is edited by accident (no password: Review > Unprotect Sheet).",
          "To see only the rows you have not answered yet, use the arrow on the 'Your decision' heading and tick 'Blanks' only."]
wb = Workbook()
add_start_sheet(
    wb, "Checking the tool's work: institution names",
    steps=["Read the two names side by side (the blue columns).",
           "In the yellow column, pick Accepted, Rejected or Not sure from the list.",
           "If you pick Rejected, pick a reason in the next yellow column. Then go to the next row."],
    meanings=["Accepted = the two names are the SAME institution (a different spelling, abbreviation, translation or typo).",
              "Rejected = the tool was wrong: they are different institutions, or one is only a part of the other.",
              "Not sure = you cannot tell. A short note is welcome but not required.",
              "Tip: rows of the same institution sit together in the same shaded band. Click a link if you want more context; "
              "the ROR links are a helpful guess and can be wrong."],
    examples=[("Universitaet Heidelberg   /   University Heidelberg", "Accepted: same university", "Accepted"),
              ("Cornell University Library   /   Cornell University", "Rejected: one is part of the other", "Rejected"),
              ("Ohio State University   /   Iowa State University", "Rejected: different institution", "Rejected")],
    columns=column_guide(LABELS, "The spelling as it appears in the registry.",
                         "The main name of its group: the spelling that most repositories use."),
    layout=LAYOUT,
    footer="You can stop at any time and send the file back. Unfinished sheets are fine. Thank you!")

REASONS = ["Different institution", "One is part of the other", "Other"]
PROMPT = "Accepted = same institution. Rejected = not the same. Not sure = you cannot tell."
INTRO = ("For each row: read the two names, then pick Accepted, Rejected or Not sure in the yellow column. If Rejected, pick a reason. "
         "Rows of one institution sit together. You may stop at any time.")
INTRO_DROPPED = ("An EARLIER version of the tool grouped these names together; the newer version no longer does. Same question: "
                 "are the two names the same institution? Pick Accepted, Rejected or Not sure. You may stop at any time.")

names = [f"Batch {i}" for i in range(1, len(sheets) + 1)] + ["Dropped merges"]
for i, rows in enumerate(sheets):
    add_review_sheet(wb, names[i], f"Batch {i + 1} of {len(sheets)}: did the tool group these names correctly?", INTRO, rows,
                     LABELS, REASONS, PROMPT, prev_next=(None, names[i + 1]))
add_review_sheet(wb, "Dropped merges", f"Extra sheet ({len(dropped)} rows): names an earlier version grouped, the newer one does not",
                 INTRO_DROPPED, dropped, LABELS, REASONS, PROMPT)

info = wb.create_sheet("_info")
for k, v in [("generated", datetime.datetime.now().isoformat(timespec="seconds")), ("source table", TABLE),
             ("merged names", sum(len(s) for s in sheets)), ("groups", len(groups)),
             ("dropped merges (older ruleset)", f"{len(dropped)} from {OLD_REF}"), ("rows per sheet", BATCH), ("random seed", SEED)]:
    info.append([k, v])
info.sheet_state = "hidden"
wb.save(OUT)
print(f"wrote {OUT}: {sum(len(s) for s in sheets)} merged names in {len(groups)} groups across {len(sheets)} sheets "
      f"({[len(s) for s in sheets]}) + 1 extra sheet with {len(dropped)} dropped merges")
