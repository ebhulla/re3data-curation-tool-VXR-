"""Build the editor review workbook (Excel) for the PARENT LINKS the tool made. Run from the repo root:

    python experiments/review_parents.py [sample_size]          # default 300 random links, in sheets of 100 (use 1455 for all)

Output: review/parent_links_review.xlsx
Question for the editor: "Is the second name really the institution that the first name belongs to?"
The sample is drawn at random (seed 7) and dealt to sheets at random; inside each sheet, rows with the same parent sit together
in a shaded band. The tool's confidence is hidden until the editor decides; it is High when ROR itself lists the first name as a
part of the second, Low when both have ROR records but ROR shows no link, and Medium otherwise.
Look and behavior are shared with the merges workbook (experiments/review_lib.py).
Developed with AI assistance (Claude); see docs/AUTHORSHIP.md.
"""
import datetime
import os
import random
import sys

import pandas as pd
from openpyxl import Workbook

sys.path.insert(0, os.getcwd())
from experiments.review_lib import add_review_sheet, add_start_sheet, column_guide, load_repos, load_ror  # noqa: E402

SAMPLE = int(sys.argv[1]) if len(sys.argv) > 1 else 300
BATCH, SEED = 100, 7
TABLE = "data/normalized_names.csv"
OUT = "review/parent_links_review.xlsx"
os.makedirs("review", exist_ok=True)

table = pd.read_csv(TABLE)
ror = load_ror()
repos = load_repos()
links = table.dropna(subset=["parent_canonical"])[["name", "parent_canonical", "parent_name"]].values.tolist()


def related_in_ror(unit, parent):
    hu, hp = ror.get(unit), ror.get(parent)
    if not (hu and hp):
        return None
    up = any(r.get("id") == hp["ror_id"] and r.get("type") == "parent" for r in hu.get("relationships", []))
    down = any(r.get("id") == hu["ror_id"] and r.get("type") == "child" for r in hp.get("relationships", []))
    return up or down


def confidence(unit, parent):
    rel = related_in_ror(unit, parent)
    if rel is None:
        return "Medium: there is no ROR record to compare"
    if rel:
        return "High: ROR lists the first name as a part of the second"
    if ror[unit]["ror_id"] == ror[parent]["ror_id"]:
        return "Medium: both names match the same ROR record"
    return "Low: ROR shows no link between the two"


rng = random.Random(SEED)
rng.shuffle(links)
sample = links[:SAMPLE]
n_sheets = max(1, -(-len(sample) // BATCH))
size = -(-len(sample) // n_sheets)
sheets = []
for i in range(n_sheets):
    chunk = sample[i * size:(i + 1) * size]
    chunk.sort(key=lambda x: (x[1].lower(), x[0].lower()))          # same parent together inside each sheet
    sheets.append([{"group": p, "first": u, "second": p, "conf": confidence(u, p), "key": p} for u, p, _ in chunk])

LABELS = {"first": "Unit (department, library, centre)", "second": "The institution above it, according to the tool",
          "ror_first": "ROR record for the unit", "ror_second": "ROR record for the institution", "ror": ror, "repos": repos}
n_rows = sum(len(s) for s in sheets)
LAYOUT = [f"Sheets: this page, then Batch 1 to Batch {len(sheets)} (about {n_rows // len(sheets)} rows each, {n_rows} rows in all).",
          "Each row is ONE unit (a department, library or centre) and the institution the tool placed above it.",
          "Rows with the same institution above them sit together in a shaded band. Which rows land on which sheet is random, "
          "so a partly finished review is still a fair sample.",
          "Only the yellow cells can be changed; the rest is locked so nothing is edited by accident (no password: Review > Unprotect Sheet).",
          "To see only the rows you have not answered yet, use the arrow on the 'Your decision' heading and tick 'Blanks' only."]
wb = Workbook()
add_start_sheet(
    wb, "Checking the tool's work: departments and their institutions",
    steps=["Read the two names: the first is a unit (a department, library or centre), the second is the institution above it.",
           "In the yellow column, pick Accepted, Rejected or Not sure from the list.",
           "If you pick Rejected, pick a reason in the next yellow column. Then go to the next row."],
    meanings=["Accepted = the second name is the institution that the first name belongs to.",
              "Rejected = it is not: the first name is not part of the second one, or it belongs to a different institution.",
              "Not sure = you cannot tell. A short note is welcome but not required.",
              "Tip: rows with the same institution above them sit together in the same shaded band. Click a link if you want more "
              "context; the ROR links are a helpful guess and can be wrong."],
    examples=[("Oxford e-Research Centre   /   University of Oxford", "Accepted: a centre of that university", "Accepted"),
              ("Cornell University Library   /   Iowa State University", "Rejected: belongs to a different institution", "Rejected"),
              ("Smithsonian Institution   /   Smithsonian Libraries", "Rejected: not a part of it", "Rejected")],
    columns=column_guide(LABELS, "A department, library or centre, as it appears in the registry.",
                         "The institution the tool says the unit belongs to (a main name: the spelling most repositories use)."),
    layout=LAYOUT,
    footer="You can stop at any time and send the file back. Unfinished sheets are fine. Thank you!")

REASONS = ["Not a part of this institution", "Belongs to a different institution", "Other"]
PROMPT = "Accepted = the second name is the institution the first one belongs to. Rejected = it is not."
INTRO = ("For each row: is the second name really the institution that the first name belongs to? Pick Accepted, Rejected or Not sure "
         "in the yellow column. If Rejected, pick a reason. Rows with the same institution above them sit together. You may stop at any time.")
names = [f"Batch {i}" for i in range(1, len(sheets) + 1)]
for i, rows in enumerate(sheets):
    add_review_sheet(wb, names[i], f"Batch {i + 1} of {len(sheets)}: is the second name the institution above the first?", INTRO, rows,
                     LABELS, REASONS, PROMPT, prev_next=(None, names[i + 1] if i + 1 < len(names) else None))

info = wb.create_sheet("_info")
for k, v in [("generated", datetime.datetime.now().isoformat(timespec="seconds")), ("source table", TABLE),
             ("parent links in table", len(links)), ("sample", len(sample)), ("random seed", SEED)]:
    info.append([k, v])
info.sheet_state = "hidden"
wb.save(OUT)
print(f"wrote {OUT}: {len(sample)} of {len(links)} parent links in {len(sheets)} sheets {[len(s) for s in sheets]}")
