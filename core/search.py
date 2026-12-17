"""First-letters search, same rule as the Assign Fee page:
a typed word must match the START of a word, not the middle."""
import re

from django.db.models import Q

# Request parameter -> Student field
STUDENT_PARAMS = {
    "q_name": "name",
    "q_father": "father_name",
    "q_adm": "admission_no",
    "q_phone": "phone",
}


def word_start(queryset, field, text):
    for word in text.split():
        pattern = r"(^|[^a-z0-9\u0600-\u06ff])" + re.escape(word)
        # A word typed with its own punctuation ("-0001") still matches from the start of the text.
        queryset = queryset.filter(
            Q(**{f"{field}__istartswith": word}) | Q(**{f"{field}__iregex": pattern})
        )
    return queryset


def student_search(queryset, params, prefix=""):
    for param, field in STUDENT_PARAMS.items():
        queryset = word_start(queryset, prefix + field, params.get(param, ""))
    return queryset
