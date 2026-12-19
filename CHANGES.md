# Changelog

Write one entry here every time you build a new exe and send it to the
client. This helps you (and them) know what changed and when.

## v1.5 - 2026-12-19
- What changed:
  - Result Sheet (Exams > an exam > Result Sheet, also the printed sheet) now has a "Father" column right after the student's name.
- New fields/tables added? no (no database change, no migration).
- Exe file sent to client: NOT BUILT YET (build it from this version and test on a real Windows PC first, see docs/EXE_TEST.md)

## v1.4 - 2026-12-19
- What changed:
  - Student now has 3 phone numbers: "Parent's phone number" (as before) plus "Phone number 2" and "Phone number 3" (both optional, e.g. mother / WhatsApp / emergency).
  - The same rules apply to all three: digits, +, - and space only, up to 20 characters.
  - The phone search box on Students (and Fees, Class pages) looks in all 3 numbers.
  - Student list and student page show every filled number; Fee Defaulters page and its Excel file show all numbers in one column, separated by " / ".
  - Old students keep their existing number (it stays in the first field); the two new fields start empty.
- New fields/tables added? yes (students_student.phone2, phone3; migration students/0002 runs by itself when the app starts or after a restore).
- Exe file sent to client: NOT BUILT YET (build it from this version and test on a real Windows PC first, see docs/EXE_TEST.md)

## v1.3 - 2026-12-17
- What changed:
  - Simultaneous payments can no longer collect more than the balance.
  - Only the main admin can delete a student; students with payments cannot be deleted.
  - Only the main admin can delete a payment.
  - Student photos need a login (the school logo on the login page stays public).
  - If port 8000 is busy, a single PC uses the next free port; LAN mode shows a message.
  - License Machine ID no longer depends on wmic, USB drives, PC name or network.
  - Only the latest 3 backups are kept; older ones are deleted automatically.
  - Receipt numbers now come from a counter that never goes back, so a number is not reused even if a payment is deleted.
  - New Backup & Restore page (sidebar > Administration, staff only): "Backup now" saves database + photos in one zip, download/delete saved backups, restore from a saved backup or an uploaded zip (main admin only, type RESTORE to confirm, safety backup taken first).
  - New Fee Defaulters page (sidebar > Fees > Reports): students who still owe fees, with filters (session, class, sort by highest balance, include students who left). "Download Excel" gives a real .xlsx file; "Print" gives a print-ready list (choose Save as PDF for a PDF).
  - New Fee Vouchers page (sidebar > Fees > Fee Vouchers, and a "Fee voucher" button on each student's fees page): one A4-landscape voucher per student who owes fees, with 1-3 copies side by side (Student / School / Bank), last date and an optional note. Pick session and class to print a whole class at once.
  - New Promote Students page (Classes > "Promote students"): move the students of one class to the next class at year end, or mark them "Passed out" for the last class. Untick students who failed to keep them in the same class. A backup ("before-promotion") is saved automatically first, so a mistake can be undone from Backup & Restore. Old exam results stay with the old exam.
  - Dashboard shows a reminder if there is no backup or the last one is 7+ days old.
- New fields/tables added? yes (fees_receiptcounter; the migration fills it from existing receipts). Backups are saved in SchoolManagementData\backups.
- Exe file sent to client: SchoolManagementSystem.exe

## v1.2 - 2026-12-17
- What changed:
  - No black console window any more (exe built with console disabled); errors go to SchoolManagementData\SchoolManagement.log and a pop-up.
  - New Change Password page (sidebar > Account > Change Password) for every user.
  - The app now opens automatically in its own Google Chrome app window, without address bar or tabs (default browser if Chrome is not installed).
  - New "Exit application" button in the sidebar (desktop exe only) to stop the app.
  - Double-clicking the exe while it is already running just opens the browser.
  - First-time admin login is shown in a pop-up instead of the console.
  - School name / student name now clearly visible (white) on the dark banners.
- New fields/tables added? no
- Exe file sent to client: SchoolManagementSystem.exe

## v1.1 - 2026-12-16
- What changed (look and feel only):
  - New professional design (one stylesheet, colours changeable in one place).
  - Everything works offline: Bootstrap, icons and fonts are bundled, no internet needed.
  - New sidebar with search, School Profile link (staff only) and mobile menu.
  - New split-screen login page with school logo, name and tagline.
  - New dashboard: stat cards, quick actions, class table, recent admissions and payments.
  - Same header, status badges, avatars and empty states on all list, detail and form pages.
  - Student profile page with fee summary; clearer forms and delete confirmation.
  - Dashboard charts: fee collected (last 6 months) and pending fees by class (Chart.js bundled locally).
  - Redesigned fee receipt (A5, amount in words, PAID / PARTIAL stamp), result card (A4, logo watermark)
    and result sheet (A4 landscape), all print friendly.
- New fields/tables added? no
- Exe file sent to client: SchoolManagementSystem.exe

## v1.0 - 2026-12-15
- First version sent to the client.
- School Profile moved to the top of the sidebar.
- Packaged as a Windows exe (Nuitka), data saved outside the exe in
  SchoolManagementData.
