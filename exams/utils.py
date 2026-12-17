"""Result calculations shared by the result card, the cards page and the sheet."""
from decimal import Decimal

from django.conf import settings

from .models import Result

GRADES = [(90, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D"), (40, "E")]
ZERO = Decimal("0")


def grade_for(percentage):
    for limit, grade in GRADES:
        if percentage >= limit:
            return grade
    return "F"


def _percentage(obtained, total):
    if not total:
        return ZERO
    return (Decimal(obtained) * 100 / Decimal(total)).quantize(Decimal("0.01"))


def build_cards(exam, students):
    """Return one result dict per student (same order as `students`)."""
    subjects = list(exam.school_class.subjects.all())
    marks = {}
    for result in Result.objects.filter(exam=exam):
        marks.setdefault(result.student_id, {})[result.subject_id] = result.obtained_marks

    totals = {sid: sum(m.values(), ZERO) for sid, m in marks.items()}
    pass_percentage = Decimal(settings.PASS_PERCENTAGE)
    grand_total = sum(s.total_marks for s in subjects)

    cards = []
    for student in students:
        student_marks = marks.get(student.pk, {})
        rows, obtained_sum = [], ZERO
        all_passed, complete = True, bool(subjects)
        for subject in subjects:
            obtained = student_marks.get(subject.pk)
            if obtained is None:
                complete = False
                rows.append({"subject": subject, "total": subject.total_marks,
                             "obtained": None, "grade": "-", "passed": None})
                continue
            obtained_sum += obtained
            passed = obtained * 100 >= pass_percentage * subject.total_marks
            all_passed = all_passed and passed
            rows.append({
                "subject": subject,
                "total": subject.total_marks,
                "obtained": obtained,
                "grade": grade_for(_percentage(obtained, subject.total_marks)),
                "passed": passed,
            })

        percentage = _percentage(obtained_sum, grand_total)
        if not student_marks:
            outcome = "No marks"
        elif not complete:
            outcome = "Incomplete"
        else:
            outcome = "Pass" if all_passed else "Fail"

        position = None
        if student.pk in totals and complete:
            mine = totals[student.pk]
            position = 1 + sum(1 for t in totals.values() if t > mine)

        cards.append({
            "exam": exam,
            "student": student,
            "rows": rows,
            "total": grand_total,
            "obtained": obtained_sum,
            "percentage": percentage,
            "grade": grade_for(percentage) if student_marks else "-",
            "outcome": outcome,
            "position": position,
        })
    return cards
