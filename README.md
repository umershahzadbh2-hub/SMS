# School Management System (Django)

Features in this version
- **Admissions**: auto admission number (ADM-2026-0001), photo, class, status, up to 3 phone numbers per student
- **Classes**: boys / girls counts, student lists with Boys / Girls tabs, subjects per class
- **Fees**: Admission Fee, Annual Fund, Paper Fund, Board Registration Fee, Board Exams Fee, Fine
  - assign a fee to one student or a whole class, partial payments, printable receipts
  - **sessions (calendar year)**: fees belong to a session; the same fee can be assigned again in a new
    session, while one-time fees (Admission, Board Registration) are never repeated
  - pending / partial / paid filters, collection report by fee type, class and session
- **School Profile**: name, logo, address, phone, principal and currency are set inside the app (sidebar -> School Profile) and appear on receipts, result cards and the login page
- **Exams**: class-wise exams, marks entry per subject, result card, all cards, class result sheet
- Login required everywhere, Django admin at `/admin/`

## Setup
```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py makemigrations core academics students fees exams
python manage.py migrate
python manage.py seed_defaults    # creates the 6 default fee types + the current session
python manage.py createsuperuser
python manage.py runserver
```
Open http://127.0.0.1:8000/ and log in.

## First steps in the app
1. Classes -> Add Class, then add Subjects inside each class
2. Fees -> Fee Types: set the default amount of each fee
3. New Admission
4. Fees -> Assign Fee (one student or the whole class), then receive payments
5. Exams -> Add Exam, enter marks subject by subject, print result cards

## Settings (environment variables, all optional)
`SCHOOL_NAME`, `SCHOOL_ADDRESS`, `SCHOOL_CURRENCY`, `DJANGO_SECRET_KEY`,
`DJANGO_DEBUG` (1/0), `DJANGO_ALLOWED_HOSTS`.
Pass percentage and grade scale: `PASS_PERCENTAGE` in `config/settings.py`, `GRADES` in `exams/utils.py`.

## Project layout
`config/` settings and urls, `core/` dashboard and shared helpers, `academics/` classes and subjects,
`students/` admissions, `fees/` fee types, charges, payments, `exams/` exams and results.
