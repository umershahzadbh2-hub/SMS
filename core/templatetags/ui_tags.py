from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import hashlib

from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def page_url(context, page_number):
    """Current URL with ?page=N while keeping all other filters."""
    query = context["request"].GET.copy()
    query["page"] = page_number
    return "?" + query.urlencode()


@register.simple_tag(takes_context=True)
def nav_active(context, *url_names):
    match = getattr(context["request"], "resolver_match", None)
    if match and match.url_name in url_names:
        return "active"
    return ""


@register.filter
def money(value):
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return value if value not in (None, "") else "0"
    if number == number.to_integral_value():
        return f"{number:,.0f}"
    return f"{number:,.2f}"


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
    "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
    "Eighteen", "Nineteen",
]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
MAX_WORDS_AMOUNT = 999999999  # 99,99,99,999


def _below_thousand(n):
    parts = []
    hundreds, n = divmod(n, 100)
    if hundreds:
        parts.append(f"{_ONES[hundreds]} Hundred")
    if n >= 20:
        parts.append(_TENS[n // 10] + (f" {_ONES[n % 10]}" if n % 10 else ""))
    elif n:
        parts.append(_ONES[n])
    return " ".join(parts)


def _integer_words(n):
    """Indian numbering: Thousand, Lakh, Crore."""
    if n == 0:
        return "Zero"
    parts = []
    for size, name in ((10**7, "Crore"), (10**5, "Lakh"), (1000, "Thousand")):
        chunk, n = divmod(n, size)
        if chunk:
            parts.append(f"{_below_thousand(chunk)} {name}")
    if n:
        parts.append(_below_thousand(n))
    return " ".join(parts)


@register.filter
def amount_in_words(value):
    """1250 -> 'One Thousand Two Hundred Fifty'. Works for 0 to 99,99,99,999.
    Paise (if any) are added as 'and Fifty Paise'. Returns '' for anything invalid."""
    try:
        number = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        return ""
    if number < 0 or number > MAX_WORDS_AMOUNT + Decimal("0.99"):
        return ""
    rupees = int(number)
    paise = int((number - rupees) * 100)
    words = _integer_words(rupees)
    if paise:
        words += f" and {_integer_words(paise)} Paise"
    return words


@register.simple_tag
def static_v(path):
    """Static URL plus a fingerprint of the file's content, so the browser never
    reuses a cached copy from an older version or another project on the same address."""
    url = static(path)
    found = finders.find(path)
    if not found:
        return url
    with open(found, "rb") as handle:
        digest = hashlib.md5(handle.read()).hexdigest()[:10]
    return f"{url}?v={digest}"
