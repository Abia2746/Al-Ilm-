"""Test-driven, bounded repair of one explicitly named top-level Python function.

Never execute repository modules. Tests use the existing restricted AST interpreter.
"""
import ast
import re
from snippet_runner import run_cases
from source_change import prepare_source_change


def locate(source, name):
    if not isinstance(source, str) or not source.endswith("\n") or len(source) > 100000 or "\x00" in source or "\r" in source:
        raise ValueError("Use LF-normalized Python source under 100 kB.")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}", name):
        raise ValueError("Choose one named Python function.")
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        raise ValueError("Original module must parse before a scoped repair.") from None
    # Reject multiple or asynchronous definitions with the same name.
    matches = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
    if len(matches) != 1 or not isinstance(matches[0], ast.FunctionDef) or matches[0].decorator_list:
        raise ValueError("Choose one unique, undecorated top-level Python function.")
    node = matches[0]
    lines = [line + "\n" for line in source[:-1].split("\n")]
    snippet = "".join(lines[node.lineno-1:node.end_lineno])
    if len(snippet) > 5000:
        raise ValueError("Function exceeds the supported test size.")
    return node, lines, snippet


def repair_step(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid repair request.")
    path = payload.get("path")
    if not isinstance(path, str) or not path.endswith(".py"):
        raise ValueError("Test-driven repair supports Python source files only.")
    source, name, cases = (payload.get(k) for k in ("source", "function", "cases"))
    node, lines, original = locate(source, name)
    baseline = run_cases({"source": original, "cases": cases})
    if baseline["passed"] == baseline["total"]:
        raise ValueError("All supplied tests already pass. Supply a failing case to demonstrate the bug.")
    if payload.get("action") == "inspect":
        return {"function_source": original, "baseline": baseline, "start_line": node.lineno, "end_line": node.end_lineno}
    if payload.get("action") == "search":
        return search_operator_repair(payload, original, baseline)
    if payload.get("action") != "evaluate":
        raise ValueError("Unsupported repair action.")
    candidate = payload.get("candidate")
    if not isinstance(candidate, str) or len(candidate) > 5000 or "\r" in candidate or "\x00" in candidate:
        raise ValueError("Supply a bounded Python function replacement.")
    candidate = candidate.strip("\n") + "\n"
    other, replacement_lines, replacement = locate(candidate, name)
    if other.lineno != 1 or other.end_lineno != len(replacement_lines) or replacement != candidate:
        raise ValueError("Return only the replacement function.")
    if ast.dump(node.args) != ast.dump(other.args) or node.returns is not None or other.returns is not None:
        raise ValueError("The original function signature must be preserved.")
    tested = run_cases({"source": candidate, "cases": cases})
    result = {"baseline": baseline, "candidate_tests": tested, "eligible": False}
    if tested["passed"] != tested["total"]:
        return result
    revised = "".join(lines[:node.lineno-1]) + candidate + "".join(lines[node.end_lineno:])
    review = prepare_source_change({"path": path, "original": source, "revised": revised})
    return {**result, "eligible": True, "revised": revised, "patch": review["patch"], "check": review["check"]}


# Bounded, test-driven mutation search. No benchmark names, expected answers,
# arbitrary code execution, external model or provider credentials are involved.
def operator_candidates(source):
    import io
    import tokenize
    families = (("+", "-", "*", "/", "//", "%"), ("==", "!=", "<", "<=", ">", ">="))
    alternatives = {op: tuple(x for x in family if x != op) for family in families for op in family}
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    candidates = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.OP or token.string not in alternatives:
            continue
        start = offsets[token.start[0]-1] + token.start[1]
        end = offsets[token.end[0]-1] + token.end[1]
        for replacement in alternatives[token.string]:
            candidates.append(source[:start] + replacement + source[end:])
            if len(candidates) > 24:
                return []
    return candidates


def search_operator_repair(payload, original, baseline):
    # Do not search when all supplied cases pass or the test budget is too large.
    if len(original) > 1100 or baseline["total"] > 10:
        return {"eligible": False, "searched": 0, "reason": "Outside bounded search scope."}
    candidates = operator_candidates(original)
    passing = []
    for candidate in candidates:
        try:
            evaluation = repair_step({**payload, "action": "evaluate", "candidate": candidate})
        except (ValueError, RecursionError):
            continue
        if evaluation["eligible"]:
            passing.append(evaluation)
    if len(passing) != 1:
        return {"eligible": False, "searched": len(candidates), "reason": "No unique passing single-operator repair."}
    return {**passing[0], "searched": len(candidates), "method": "Bounded single-operator search"}
