"""High-confidence arithmetic and transparent automatic budget selection."""

from decimal import Decimal, localcontext
from fractions import Fraction
import json
import re

NUMBER = r"([+-]?(?:\d{1,30}(?:\.\d{1,30})?|\.\d{1,30}))"
TRAIL = r"[?.!]?(?:\s*(?:give|return|answer with) only (?:the (?:larger |smaller )?number|the answer)[.!]?)?"


def display_ratio(value):
    """Use an exact decimal when it terminates, otherwise a reduced fraction."""
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        twos += 1
        denominator //= 2
    while denominator % 5 == 0:
        fives += 1
        denominator //= 5
    if denominator != 1:
        return str(value)
    places = max(twos, fives)
    scaled = value.numerator * 2 ** (places - twos) * 5 ** (places - fives)
    if not places:
        return str(scaled)
    digits = str(abs(scaled)).zfill(places + 1)
    return ("-" if scaled < 0 else "") + digits[:-places] + "." + digits[-places:]


def exact_math(text):
    text = text.lower().strip()
    compare = re.fullmatch(
        r"which (?:number )?is (larger|greater|smaller|less),?\s*"
        + NUMBER
        + r"\s+(?:or|and)\s+"
        + NUMBER
        + TRAIL,
        text,
    )
    if compare:
        direction, a, b = compare.groups()
        if Decimal(a) == Decimal(b):
            return "The numbers are equal."
        return (max if direction in ("larger", "greater") else min)((a, b), key=Decimal)
    prefix = r"(?:what is |calculate |compute )?"
    percent = re.fullmatch(
        prefix + NUMBER + r"\s*(?:%|percent|per cent)\s+of\s+" + NUMBER + TRAIL, text
    )
    if percent:
        rate, base = map(Fraction, percent.groups())
        return display_ratio(rate * base / 100)
    ratio = re.fullmatch(
        prefix + NUMBER + r"\s*(?:/|÷|divided by)\s*" + NUMBER + TRAIL, text
    )
    if ratio:
        a, b = map(Fraction, ratio.groups())
        return display_ratio(a / b) if b else "Division by zero is undefined."
    change = re.fullmatch(
        prefix
        + r"(?:the )?(?:percentage|percent) change from\s+"
        + NUMBER
        + r"\s+to\s+"
        + NUMBER
        + TRAIL,
        text,
    )
    if change:
        old, new = map(Fraction, change.groups())
        if not old:
            return "Percentage change from zero is undefined."
        if old < 0:
            return None
        return display_ratio((new - old) * 100 / old) + "%"
    expr = re.fullmatch(
        r"(?:what is |calculate |compute )?"
        + NUMBER
        + r"\s*(plus|minus|times|multiplied by|[+*×−-])\s*"
        + NUMBER
        + TRAIL,
        text,
    )
    if not expr:
        return None
    a, op, b = expr.groups()
    with localcontext() as ctx:
        ctx.prec = 128
        a, b = Decimal(a), Decimal(b)
        if op in ("plus", "+"):
            value = a + b
        elif op in ("minus", "−", "-"):
            value = a - b
        else:
            value = a * b
        return format(value.normalize(), "f")


def auto_mode(messages):
    text = messages[-1]["content"].lower()
    if (
        re.search(r"\b(prove|debug|evaluate|synthesi[sz]e|critique)\b", text)
        or len(text) > 2500
    ):
        return "High"
    if (
        len(messages) > 1
        or len(text) > 250
        or re.search(r"\b(explain|compare|analyse|analyze)\b", text)
    ):
        return "Medium"
    return "Instant"


def arithmetic_response(text):
    result = exact_math(text)
    if result is None:
        return None
    return {
        "model": "Exact arithmetic",
        "response": json.dumps({"blocks": [{"type": "paragraph", "text": result}]}),
    }
