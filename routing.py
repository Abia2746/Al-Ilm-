"""High-confidence arithmetic and transparent automatic budget selection."""

from decimal import Decimal, localcontext
import json
import re

NUMBER = r"([+-]?(?:\d{1,30}(?:\.\d{1,30})?|\.\d{1,30}))"
TRAIL = r"[?.!]?(?:\s*(?:give|return|answer with) only (?:the (?:larger |smaller )?number|the answer)[.!]?)?"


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
