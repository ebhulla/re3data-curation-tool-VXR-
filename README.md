# re3data Curation Tool

[re3data](https://www.re3data.org) is a registry of research data repositories. Its records are curated by hand, and over time they
become inconsistent. One clear example is institution names: the same institution can be written many ways
("Université de Montpellier", "University of Montpellier"), and departments are listed next to their universities.

This project cleans up those names. The tool groups the spellings of each institution, picks one main name, and links a department
or library to the institution it belongs to, without merging the two. Editors at KIT can then check the results in Excel sheets that
this project also builds. It is part of an undergraduate research project (Purdue OUR Scholar) on AI-enhanced metadata curation for re3data.

![The five steps of the tool](figures/1_pipeline.png)

## Quick start

```bash
pip install -r requirements.txt
python normalize.py
```

This reads `data/institutions_clean.csv` (columns `repo_id` and `institution_name`) and writes three files to `out/`:

| File | What it is |
|---|---|
| `normalized_names.csv` | one row per distinct name: `cluster_id`, `canonical_name` (the main name), `parent_name`, `parent_canonical`, `n_repos`, `cluster_size` |
| `review_list.csv` | names a human should check, with the reason (currently empty: the rules in `review.py` are still to be written) |
| `report.txt` | counts and the five largest groups |

Use `--input` and `--out` for other files, for example `python normalize.py --input my_names.csv --out results/`.

On the current data it turns **6,148 names into 5,589 institutions** (559 spellings merged) and finds **1,455 parent links**. The same
input always gives the same output, because the tool uses rules only.

## How it works

1. **Blocking** (`cluster.py`). Comparing every name with every other would be 18.9 million pairs. Instead, names are indexed by their
   words, and only names that share a rare word are compared (a word used by more than 150 names is skipped). That leaves about 270,000
   pairs and keeps 99.2% of the 492 duplicate pairs we labeled.
2. **Decider** (`decider.py`). Simple rules label each pair as a *duplicate* (same institution), a *hierarchy* (one is a part of the
   other) or *unrelated*. First the names are cleaned (lowercase, no punctuation, small words dropped, variants such as "Universität"
   to "university" and "center" to "centre"). Then, in order: one name is the other plus one extra word (a word like "Library" or
   "Department" makes it a part; any other word makes it a duplicate); the cleaned names are equal; the letters are very similar
   (unless the part after the last comma differs, or the names differ by one distinctive word like "Ohio" and "Iowa"); one name contains
   the other, which is a hierarchy. Everything else is unrelated.
3. **Clusters** (`cluster.py`). Duplicates are merged into groups. The main (canonical) name of a group is the spelling used by the
   most repositories, shorter on a tie.
4. **Parent links** (`cluster.py`). A name like "A, B, C" is linked to "A, B", or to "A", if that name is in the list. The unit keeps its
   own group; the parent is only a pointer.
5. **Review list** (`review.py`). Flags groups a human should look at. This part is not written yet.

## Human review in Excel

Two workbooks let librarians check the tool's work. Every answer is a dropdown, so nothing needs typing.

| Workbook | Rows | Question for the editor |
|---|---|---|
| `review/institution_merges_review.xlsx` | 559 merged spellings, plus 47 merges an earlier version of the rules made | Are these two names the same institution? |
| `review/parent_links_review.xlsx` | all 1,455 parent links | Is the second name really the institution above the first? |

Each has a "Start here" sheet, review sheets of about 95 rows (rows of the same institution sit together), links to the ROR record and
the repository, and a hidden "how sure the tool was" that appears only after the editor answers, so it cannot sway the answer.
To rebuild them after the tool changes:

```bash
python experiments/review_workbook.py        # merges
python experiments/review_parents.py 1455    # parent links (a number smaller than 1455 draws a random sample)
```

The design, the decision words and the plan for what happens to the answers are in `docs/workflow_design.md`. A script that reads the
returned workbooks and reports accuracy is the next step.

## What is where

| Folder or file | What it holds |
|---|---|
| `normalize.py`, `decider.py`, `cluster.py`, `review.py` | The tool |
| `evaluate_decider.py`, `evaluate_clusters.py` | Score the decider and the groups against the AI judge's labels |
| `pipeline/` | Data and labeling: ROR matching, candidate pairs, the AI judge (`judge.py`), the train/validation/test split |
| `experiments/` | Baselines, fine-tuning, the audit (`audit_*.py`), the review workbooks (`review_*.py`), decider comparison tools, poster figures |
| `slurm/` | Job scripts for the Purdue Negishi cluster (judge labeling, fine-tuning) |
| `ingest/` | The database side: fetch from the re3data API, parse, save to Postgres, export to Excel |
| `review/` | The Excel workbooks for the editors |
| `figures/` | Poster figures (PNG and SVG) |
| `tests/`, `exercises/` | The test suite, and the PyTorch loss-function exercises |
| `docs/` | Design, results, authorship, references, setup notes (see below) |
| `data/` | Inputs, labels, splits and the normalized table |

Run everything from the repository root, for example `python pipeline/judge.py ...`.

## Programs you may want to run

| Command | What it does |
|---|---|
| `python evaluate_decider.py` | Scores the decider on the training pairs (`--split val` for validation; use `--split test` only once, at the end) |
| `python experiments/compare_decider_versions.py <git ref>` | Shows exactly which pair decisions changed between an old version of `decider.py` and the current one |
| `python experiments/suffix_evidence.py` | Shows how the AI judge labeled pairs where one name is the other plus one word |
| `python experiments/audit_sample.py` | Draws random samples of merges, near-misses and parent links to audit |
| `python experiments/audit_score.py --prepare`, then `python pipeline/judge.py --input data/audit_pairs.csv --out data/judged_audit.jsonl`, then `python experiments/audit_score.py` | Runs the audit: needs a Groq key in a `.env` file for the judge, then prints precision with 95% intervals |
| `python experiments/make_poster_figures.py` | Rebuilds the poster figures in `figures/` |

The fine-tuning and embedding experiments also need `torch` and `sentence-transformers` (not in `requirements.txt`); see
`docs/negishi_setup.md` for the cluster setup.

## Tools used

| Tool | Used for |
|---|---|
| Python, pandas, openpyxl | the tool, data handling, the Excel workbooks |
| RapidFuzz | fuzzy string matching in the decider and as a baseline |
| sentence-transformers, PyTorch | embedding baselines and fine-tuning (experiments only; the tool itself does not need them) |
| An open AI model (gpt-oss-120b) via Groq | the "AI judge" that labeled sample pairs for testing |
| ROR (Research Organization Registry) | matching names to registry records, and as a hint in the editor sheets |
| Slurm on Purdue's Negishi cluster | running the labeling and fine-tuning jobs |
| PostgreSQL | storing the re3data records |
| pytest, flake8, GitHub Actions | tests, code style checks, and automatic checks on every push |

## How we measured it

There was no answer key, so an AI model served as a judge. It labeled 3,400 sample pairs, answering each pair in both name orders and
keeping only pairs where the two answers agreed. The data was split so that no name appears in two parts, and the test set was used once.

- Simple string matching, off-the-shelf AI embeddings and fine-tuned embeddings all scored about the same at finding duplicates
  (F1 about 0.8 on 111 test pairs). We kept the rules because they are simple to explain and always give the same answer.
- A random audit of the tool's output, also judged by AI, found **78% of merges correct** (74 of 95; 95% interval 69-85%) and **98% of
  parent links correct** (48 of 49). This measured the version before the latest fixes, which removed most wrong merges of two kinds:
  different institutions that differ by one word, and units merged into their parent.
- The Excel workbooks are how people, not AI, will check the results.

Every number and where it came from is in `docs/poster_facts.md`.

## Known limits

- The rules miss abbreviations ("U. S." versus "United States"), accents and translations. On the test set the decider found 20 of 31 duplicates.
- A few groups are chained together through a shared short name (for example CLARIAH-ES, CLARIAH-NL and CLARIAH).
- The AI judge's labels are not human-verified, and the test set is small (111 pairs).
- `review.py` does not flag anything yet, so `review_list.csv` is empty.

## Roadmap

1. Read the editors' answers back and report human-verified accuracy (and how many of the 47 dropped merges were good ones).
2. Fix the chained merges in `cluster.py`, and write the review flags.
3. Load the clean records into PostgreSQL with SQLAlchemy: tables for institutions, their spellings and the editors' decisions.
4. A Docker setup so the tool runs the same everywhere.
5. Apply the same workflow to other fields, such as subjects and descriptions.

## Tests and code quality

```bash
python -m pytest tests -q     # 41 tests: the decider, the full tool on a small sample, the data split, the judge, the exercises
flake8                        # code style
```

Both run automatically on every push (GitHub Actions, `.github/workflows/`).

## Documentation

| File | What it is |
|---|---|
| `docs/workflow_design.md` | Design of the editor review workflow |
| `docs/poster_facts.md` | Every number, its source and how far to trust it |
| `docs/results_2026-10-14.md` | Early results: baselines, fine-tuning sweep, robustness |
| `docs/AUTHORSHIP.md` | Who wrote what, and which parts were written with AI assistance |
| `docs/references.md` | All citations |
| `docs/negishi_setup.md` | Setting up and running jobs on the Negishi cluster |
| `docs/learning_log.md`, `docs/cheatsheet.md` | Ekam's learning notes and a Python cheat sheet |
| `docs/Findings.md` | Findings from the original data ingestion |

## AI assistance, authorship and references

Parts of the code, tests, figures and documents in this repository were written with the help of Claude (Anthropic).
**Every file written with that help is listed in `docs/AUTHORSHIP.md`**, which also says what Ekam wrote himself. Commits made with the
assistant carry a `Co-Authored-By: Claude` line, so the git history is the full record.
**All citations are in `docs/references.md`**; two are also noted at the top of the source files that use them
(`pipeline/judge.py` and `pipeline/ror_context.py`). The AI judge's labels came from a model, not from people, and the documents say so wherever
numbers depend on them.

---

# Database setup (re3data to PostgreSQL)

The `ingest/` scripts pull repository data from the re3data API and store it in a Postgres database with four tables: `repositories`,
`subjects`, `contacts` and `institutions`.

- `ingest/fetch.py` gets data from the re3data API
- `ingest/parse.py` turns the raw XML into clean fields
- `ingest/db.py` saves data into the database
- `ingest/main.py` runs the full pipeline (fetch, parse, save) for all repositories
- `ingest/export.py` exports the database to an Excel file
- `ingest/schema.sql` creates the database tables

## Starting Postgres

Postgres does not start on its own in a new Codespace session. Start it
with:

```bash
sudo service postgresql start
```

Check that it is running:

```bash
sudo service postgresql status
```

You should see `online`.

## Connecting to the database

Use this command to open a connection and run SQL commands directly:

```bash
sudo su - postgres -c "psql -d re3data_toolkit"
```

This puts you inside `psql`, Postgres's command line tool. From here you
can type SQL commands directly. To leave, type `\q` and press Enter.

If you just want to run one command without staying inside `psql`, add
`-c` followed by the command in quotes:

```bash
sudo su - postgres -c "psql -d re3data_toolkit -c 'SELECT count(*) FROM repositories;'"
```

## Viewing the database

**List all tables:**

```bash
sudo su - postgres -c "psql -d re3data_toolkit -c '\dt'"
```

**Count rows in a table:**

```bash
sudo su - postgres -c "psql -d re3data_toolkit -c 'SELECT count(*) FROM repositories;'"
```

**Look at a few rows:**

```bash
sudo su - postgres -c "psql -d re3data_toolkit -c 'SELECT * FROM repositories LIMIT 5;'"
```

**Look at one repository and everything linked to it:**

```bash
sudo su - postgres -c "psql -d re3data_toolkit -c \"SELECT * FROM repositories WHERE id = 'r3d100010299';\""
sudo su - postgres -c "psql -d re3data_toolkit -c \"SELECT * FROM subjects WHERE repo_id = 'r3d100010299';\""
sudo su - postgres -c "psql -d re3data_toolkit -c \"SELECT * FROM contacts WHERE repo_id = 'r3d100010299';\""
sudo su - postgres -c "psql -d re3data_toolkit -c \"SELECT * FROM institutions WHERE repo_id = 'r3d100010299';\""
```

## Setting up the database from scratch

If the tables do not exist yet, or you want to start clean:

```bash
sudo su - postgres -c "psql -d re3data_toolkit -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'"
sudo su - postgres -c "psql -d re3data_toolkit -f ingest/schema.sql"
```

The first command wipes everything. Only run it if you mean to.

## Running the full pipeline

This fetches all repositories from re3data, parses them, and saves them
to the database. It takes about 25 to 30 minutes for all (about 3,500)
repositories.

```bash
source venv/bin/activate
python -u ingest/main.py
```

To run it in the background, so it keeps going even if you close the
terminal:

```bash
nohup python -u ingest/main.py > run_output.log 2>&1 &
```

Check progress with:

```bash
tail -f run_output.log
```

Failed records (if any) are logged to `ingest_failures.log`.

## Exporting to Excel

```bash
python ingest/export.py
```

This creates `r3d_export.xlsx` with one row per repository. Subjects,
contacts, and institutions are joined into one column each, separated by
`; `.

## Common problems

**"Connection refused" when running a database command**
Postgres is not running. Start it with the command in "Starting Postgres" above.

**"role does not exist" or a password error**
Make sure you are connecting as the `postgres` user, using
`sudo su - postgres -c "..."` as shown above, not plain `psql`.
