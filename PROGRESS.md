# PROGRESS
Progress: 2 of 2 steps done (100%), 0 left. Step 1 (3 phone numbers, v1.4) and Step 2 (Father on Result Sheet, v1.5).
Accepted by you: Step 1 (you sent the next request; tell me if this is wrong). Step 2: not yet.

## Step 2 - v1.5 - Father column on Result Sheet (2026-12-19)
- Files changed: templates/exams/exam_sheet.html (new "Father" column), tools/seed_data.py (now also seeds subjects, exams, marks and checks the Result Sheet),
  docs/VOLUME_TEST.md, docs/EXE_TEST.md, docs/ROLLBACK.md, CHANGES.md, VERSION (1.5.0).
- Files added: exams/tests.py (7 tests).
- Data line: no stored field or table changed, no migration, so section 7F is NOT NEEDED. makemigrations --check: no changes.
- Checks: Tests: 93 passed (86 + 7 new), RAN. Volume test: 1,000 / 10,000 / 100,000 students, Result Sheet rows, marks total and father names correct, RAN. Exe: NOT RUN.
- Security (this step): father name is escaped by Django templates (script text shown as plain text), RAN in test; sheet needs login, RAN in test.
- Printing on paper: NOT RUN (I cannot print here). Check one printed sheet on A4 landscape (EXE_TEST.md step k).

## Step 1 - v1.4 - Student has 3 phone numbers (2026-12-19)
- Files changed: students/models.py, forms.py, admin.py, migrations/0002_student_extra_phones.py, core/search.py, fees/views.py, student and fee templates.
- Checks: 70 old tests + 16 new, RAN; migration on a COPY of your db.sqlite3 RAN (old number unchanged, new fields empty).
- Old backup restore after the migration: NOT RUN here (EXE_TEST.md step j).

## Open problems
- MINOR: Fee Defaulters and Result Sheet have no pages (old behaviour); 4.5 s for a class of 10,000 students.
- MINOR: no length / format rule for phone numbers (same as before).
- NOT DONE: User_Guide PDFs not updated for the new phone fields and the Father column.
- No performance target given (see docs/VOLUME_TEST.md).
