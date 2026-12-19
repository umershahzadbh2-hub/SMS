# Volume test (Operating Rules 7C) - v1.5 (Student phone numbers + Father column on Result Sheet)

Script: `tools/seed_data.py` (works only on a test folder, creates only `TEST_` entries, removes them with `--clean`).
Tested on Claude's Linux test machine, SQLite, Django 5.2, Python 3.12. This is NOT the school's PC.
Honest limit: tested up to 100,000 students on this machine only; times on the real PC will differ.

Each level has: students (about 5% "left"), 1 fee each (1,000, every 50th is 9,999,999), payments on about 40% of
students (same day), 10 classes, 5 subjects per class, 1 exam per class with 5 marks for EVERY student, many students
per parent (one parent "TEST_Father_BIG" has every 100th student), 5 phone patterns (no number, 1, 2, 3, only 3rd).

| Students | Student list | Phone search (slowest of 3) | Fee list phone search | Add 1 student | Fee Defaulters page | Defaulters Excel | Result Sheet of 1 class (rows) | DB size | Totals correct | Result |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1,000 | 0.04 s | 0.01 s | 0.03 s | 0.006 s | 0.07 s | 0.07 s | 0.02 s (100) | 0.8 MB | Yes | PASS, RAN |
| 10,000 | 0.05 s | 0.06 s | 0.18 s | 0.007 s | 0.81 s | 0.45 s | 0.19 s (1,000) | 6.0 MB | Yes | PASS, RAN |
| 100,000 | 0.08 s | 0.47 s | 1.83 s | 0.013 s | 9.86 s | 5.40 s | 4.46 s (10,000) | 61.6 MB | Yes | RAN, no target given (see below) |

Checked at every level (RAN): no error; student count, phone-search counts (all 3 numbers), number of defaulters and
the balance total equal the numbers worked out from the seed rule (page and Excel); Result Sheet row count, the sum
of all marks, and a father name in EVERY row equal the seed rule; no duplicate admission numbers; add, edit and delete
of a student keep all 3 numbers.

Not covered here: backup/restore with the big data (NOT TESTED in this run; the backup feature has its own tests).

Open points:
- No performance target (e.g. "page opens in 2 seconds") is written anywhere, so 100,000 has no PASS/FAIL. A real school has far fewer students.
- Old behaviour, not new: Fee Defaulters and Result Sheet pages have no pages (pagination). A class of 10,000 students takes 4.5 s; a normal class of 30 to 60 students is instant.

Repeat on the real PC (use a COPY of the data folder, never the real one):
1. `$env:SCHOOL_DATA_DIR = "C:\Users\DELL\SchoolManagementData_test"` (PowerShell)
2. `python tools\seed_data.py --level 10000`
3. `python tools\seed_data.py --clean`
