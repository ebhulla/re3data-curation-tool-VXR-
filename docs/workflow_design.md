# Editor review workflow: design (draft for discussion with Prof. Witt)

Status: **draft, not yet agreed.** Items marked **[confirm]** are proposals that need a decision from Prof. Witt or the KIT editors.
Written with AI assistance (see `docs/AUTHORSHIP.md`); the decisions are Ekam's and Prof. Witt's.

## 1. Purpose
The normalization tool (`python normalize.py`) groups spelling variants of institution names and links units to parent institutions.
Its merges were measured only by an AI judge (78% of 95 judged merges correct on a random sample, 95% interval 69-85%, before the latest
fixes). This workflow adds **human verification**: KIT editors accept or reject the tool's proposals side by side with ROR records.
It produces (a) editor-verified accuracy numbers and (b) clean, approved records for the database.

## 2. Scope and the generic idea
Today the proposals are institution merges. Next semester they may be subject or description corrections. To avoid redesigning the workflow
each time, every automated improvement is turned into a list of **proposals in one fixed format** (the *review packet*, section 5). Editors
always do the same thing: read a proposal, look at the evidence, pick a decision. Only the evidence columns change per field.

## 3. Roles
| Role | Who | Does |
|---|---|---|
| Analyst | Ekam | generates the packet, loads decisions, reports accuracy, fixes the tool |
| Editors | KIT librarians | review proposals and record decisions |
| Supervisor | Prof. Witt | approves the design, decides what happens to rejected items |

## 4. Steps
1. **Generate.** The tool writes its proposals (`out/normalized_names.csv`); `experiments/review_sheet.py` turns them into a review sheet
   (one row per merged name) with ROR records as hints and a list of reasons to look closely.
2. **Pilot.** One editor reviews about 100 rows; we check timing and wording, then fix the instructions. **[confirm size]**
3. **Review.** Editors fill in the decision column (dropdown) and optional notes; they may stop at any point.
4. **Return.** The sheet comes back as a file; the Analyst checks it for missing or invalid decisions.
5. **Ingest.** Decisions are loaded into the database (`merge_review` table, section 9) and into the evaluation script.
6. **Measure.** Report editor-verified precision (with an interval), agreement between editors, and the most common error types.
7. **Improve.** Rejections become test cases for the rules, or new rules; regenerate and repeat.

## 5. The review packet (generic format)
| Column | Meaning | Institutions today | A future field |
|---|---|---|---|
| Row | proposal ID | 1, 2, 3 ... | same |
| Priority | where to look first | High / Medium / Low | same |
| Current value | what is in re3data now | the name | the current subject or description |
| Proposed change | what the tool suggests | "grouped with *canonical name*" | "replace with ..." |
| Evidence (several columns) | what helps the decision | ROR record and link for each name, repositories using the name, why flagged | model reason, source text |
| **Your decision** | dropdown | Accepted / Rejected / Unrelated / Not sure | same |
| Notes | optional | free text | same |

Adding a field means writing a generator that outputs these columns; the editors' routine and the ingestion step stay the same.

## 6. Decision words
| Decision | Means for an institution merge | Example |
|---|---|---|
| **Accepted** | the two names are the same institution (spelling, abbreviation, translation, typo) | "Université de Montpellier" and "University of Montpellier" |
| **Rejected** | related but not the same: one is a part of the other | "Cornell University Library" and "Cornell University" |
| **Unrelated** | completely different institutions | "Ohio State University" and "Iowa State University" |
| **Not sure** | cannot tell from what is shown | add a note |

**[confirm]** whether "Rejected" should mean "part of" (as above) or simply "the tool was wrong", and whether editors want a separate
decision for "same institution but the suggested canonical name is wrong".

## 7. Sampling and order
Two tabs, because the two goals conflict:
- **Measure tab:** a random sample (seeded, reproducible). Gives an unbiased accuracy number.
- **Fix tab:** the likeliest mistakes first (ROR IDs differ, one name contains the other, names differ by one word). Finds errors fastest.

Reviewing everything (559 merged names at the last run) is possible but not required; **[confirm]** the number of rows per editor per session.

## 8. Quality control
- **Overlap:** two editors review the same 20-30 rows; report how often they agree. If they disagree often, the instructions need work.
- **Control rows:** a few rows with known answers, to detect careless review.
- **ROR is a hint, not truth.** ROR matches are automatic and sometimes wrong; the instructions tell editors to trust the names first.
- **Anchoring:** the Measure tab hides the "look closely because" column so it cannot bias the sample.

## 9. What happens to decisions
| Decision | Action |
|---|---|
| Accepted | keep the merge; mark the cluster member as verified |
| Rejected | split the member from the cluster, keep a parent link if it is a part; add the pair to the tool's tests |
| Unrelated | split the member from the cluster; add the pair to the tool's tests |
| Not sure | leave as is; list for a second reviewer |

Storage (PostgreSQL, the project's existing database): `canonical_institution`, `institution_variant` (name to institution), a
`canonical_id` on the existing `institutions` table, and `merge_review` (name, canonical, decision, reviewer, date). Loading is idempotent
(re-running gives the same state). See the roadmap in section 12.

## 10. Metrics
Editor-verified merge precision with a 95% interval; editor agreement; share of proposals rejected; time per row; most frequent error
types; number of rule changes made as a result.

## 11. Risks
| Risk | Mitigation |
|---|---|
| reviewer fatigue or low return rate | pilot first; priority order; "stop any time" instruction |
| "part of" is ambiguous for some institutions | example table in the guide, a notes column, second reviewer on disagreements |
| ROR hints bias editors toward "Accepted" | Measure tab hides the hints' reasons; instructions say names come first |
| the tool changes after the sheet is made | the sheet records the tool version and date |

## 12. Roadmap beyond this semester
- **PostgreSQL loader** with SQLAlchemy (tables in section 9).
- **Docker**: one image that runs `normalize.py`, and a compose file with Postgres, so the tool runs the same everywhere.
- **Other fields**: subjects and descriptions, using the same packet and decision flow.

## 13. Open decisions for Prof. Witt
1. Meaning of "Rejected" (section 6).
2. Rows per editor per session, and whether to start with a pilot of about 100.
3. Excel or Google Sheets.
4. Who receives the results, and what happens to a rejected merge in the live registry.
5. Timeline: pilot sheet during dead week, hand-off before finals. **[confirm]**
