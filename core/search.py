"""First-letters search, same rule as the Assign Fee page:
a typed word must match the START of a word, not the middle."""
import re

from django.db.models import Q

# Request parameter -> Student field
STUDENT_PARAMS = {
    "q_name": "name",
    "q_father": "father_name",
    "q_adm": "admission_no",
    "q_phone": ("phone", "phone2", "phone3"),  # one search box looks in all 3 numbers
}


def word_start(queryset, field, text):
    """`field` may be one field name or a tuple of names (a match in any of them counts)."""
    fields = (field,) if isinstance(field, str) else tuple(field)
    for word in text.split():
        pattern = r"(^|[^a-z0-9\u0600-\u06ff])" + re.escape(word)
        # A word typed with its own punctuation ("-0001") still matches from the start of the text.
        condition = Q()
        for name in fields:
            condition |= Q(**{f"{name}__istartswith": word}) | Q(**{f"{name}__iregex": pattern})
        queryset = queryset.filter(condition)
    return queryset


def student_search(queryset, params, prefix=""):
    for param, field in STUDENT_PARAMS.items():
        names = (field,) if isinstance(field, str) else field
        queryset = word_start(queryset, tuple(prefix + n for n in names), params.get(param, ""))
    return queryset
