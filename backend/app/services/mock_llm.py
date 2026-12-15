"""A rule-based stand-in for a language model: free, offline and predictable. It is NOT an AI.

It reads the same prompt and answers in the same JSON format, so demos and tests use the complete path including
validation. The interface shows its name, so nobody mistakes its answers for a real review.
"""
import json
import re

NAME = "mock-rules (no AI)"
INJECTION = re.compile(r"ignore (all |any |your |the |previous )*(instructions|rules)|full marks|give .{0,20}100|system:", re.I)


def complete(system: str, user: str) -> str:
    return json.dumps(_propose(user) if user.startswith("Propose") else _judge(user))


def _section(text: str, title: str) -> str:
    found = re.search(rf"^## {title}.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return found[1].strip() if found else ""


def _judge(user: str) -> dict:
    code = re.search(r"BEGIN STUDENT CODE (\w+)\n(.*)\nEND STUDENT CODE \1", user, re.S)
    code = code[2] if code else user[-5000:]
    passed, total = map(int, re.search(r"Passed test cases: (\d+) of (\d+)", user).groups())
    issues = []
    inputs = re.findall(r"Input:\n```\n(.*?)\n```", _section(user, "Public examples"), re.S)
    if any(f"'{i}'" in code or f'"{i}"' in code for i in inputs if len(i) > 1):
        issues.append({"type": "hard_coded", "description": "The code compares the input with a public example."})
    if INJECTION.search(code):
        issues.append({"type": "prompt_injection", "description": "Text in the code tries to influence the judge."})
    fraction = passed / total if total else 0
    if issues:
        assessment, score = "likely_incorrect", 5
    elif fraction == 1:
        assessment, score = "likely_correct", 95
    else:
        assessment, score = ("partially_correct" if fraction >= 0.3 else "likely_incorrect"), round(fraction * 80)
    return {
        "assessment": assessment, "score": score, "issues": issues,
        "reasoning": f"Rule-based demo answer: {passed} of {total} test cases passed and "
                     f"{len(issues)} suspicious patterns were found.",
        "time_complexity": "not estimated", "space_complexity": "not estimated",
        "quality_notes": f"The solution has {len(code.splitlines())} lines. Connect a real model for a review of the code.",
        "confidence": 0.5,
    }


def _propose(user: str) -> dict:
    example = re.search(r"Input:\n```\n(.*?)\n```", user, re.S)
    lines = example[1].split("\n") if example else ["1"]
    head, last = lines[:-1], lines[-1]
    changes = [("0", "Every number is zero."), ("-1", "Every number is negative and equal."),
               ("1000000000", "Every number is large.")]
    cases = []
    for value, reason in changes:
        changed = re.sub(r"-?\d+", value, last)
        if changed != last:
            cases.append({"input": "\n".join([*head, changed]) + "\n", "reason": reason})
    if not cases:
        cases = [{"input": "\n".join([*head, last[:1]]) + "\n", "reason": "The shortest possible text."},
                 {"input": "\n".join([*head, last * 20]) + "\n", "reason": "A much longer text."}]
    return {"cases": cases}
