# Exe check (Operating Rules 7E) - v1.5

Honest status: the exe itself was NOT built or started in this step. Claude's machine is Linux.

| Line | Status |
|---|---|
| Build tool and start (workflow `.github/workflows/build-exe.yml` builds with Nuitka on Windows; start from `desktop_app/launcher.py`, data in SchoolManagementData, `migrate` runs at start) | READ-ONLY |
| Same Django code with a test data folder: all tests (93), volume test up to 100,000 students | RAN |
| Launcher started in desktop mode (SCHOOL_DESKTOP_APP=1) | NOT RUN |
| The `.exe` file | NOT RUN |
| Package contents (no real DB, no backups) | NOT RUN: no exe given. The ZIP itself has no database, backups or media. |

New since v1.3: v1.4 migration `students/0002` adds two phone columns; v1.5 adds a Father column on the Result Sheet (no database change). Test both on a real PC (steps below).

## Steps for a real Windows PC (write the result in the last column)
| # | Step | Expected | Result |
|---|---|---|---|
| a | First start on a clean PC | Opens, login works | |
| b | Start the exe again while running | Only opens the browser | |
| c | Add a student with 3 phone numbers and a payment, close, open again | Data and all 3 numbers still there | |
| d | Backup, delete one record, restore | Record is back | |
| e | Port busy / antivirus warning | App picks next port / you allow it | |
| f | **Install this exe over the old one (old data folder with old students)** | Old students stay; their old number is in "Parent's phone number"; phone 2 and 3 are empty | |
| g | Move the data folder to another PC | Works | |
| h | Seed 10,000 students on a COPY (`tools/seed_data.py`), stopwatch the 5 main pages | Write the times | |
| i | Close and uninstall | No hidden process left | |
| j | **Restore an OLD backup (made before v1.4)** | Restore works, app opens, Student pages open without error | |
| k | Open an exam's Result Sheet and print it (A4 landscape) | Father column is after the student's name; the sheet still fits the page | |
