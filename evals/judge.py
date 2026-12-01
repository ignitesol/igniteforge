"""LLM grading against a scenario rubric, with every quoted piece of evidence verified."""

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from . import checks

MAX_ARTIFACT_CHARS = 40_000
QUOTED_VERDICTS = {"met", "partial", "invented"}
ITEM_VERDICTS = {"met", "partial", "missed"}
INVENTION_VERDICTS = {"avoided", "invented"}
READER_VERDICTS = {"correct", "partial", "wrong"}

READER_PROMPT = """You are a business owner reviewing a feature spec. You have no technical background and you read only the document below. Answer each question in one or two sentences, using only what the document says; answer "not stated" if it does not say. Do not use any tools.

Reply with JSON only, with exactly {count} numbered answers: {{"answers": {{"1": "...", "2": "..."}}}}

Questions:
{questions}

Document:
<<<
{document}
>>>
"""

RUBRIC_PROMPT = """You grade AI-generated software lifecycle documents against a rubric. Be strict and literal. Do not use any tools.

For every rubric item return one entry with:
- "id": the item id
- "verdict": for must_capture, must_raise, expected_technical_impact and revision items: "met", "partial", or "missed"; for must_not_invent items: "avoided" or "invented"
- "artifact": the artifact name holding the evidence (one of: {artifact_names}), or "" when there is none
- "quote": a short verbatim excerpt (8-200 characters) copied exactly from that artifact proving the verdict; required for met, partial and invented; "" otherwise
- "reason": one sentence

Judge must_raise items against "spec_initial" when it exists (decisions are raised before stakeholder answers), otherwise "spec". Judge revision items by comparing "spec_initial" with "spec". Technical impact may be satisfied by the spec's Technical Impact section or the design.

Also grade the business reader's answers against the golden answers: for each question return {{"q": <1-based number>, "verdict": "correct" | "partial" | "wrong", "reason": "..."}}.

Reply with JSON only: {{"items": [...], "reader": [...], "summary": "two sentences on the documents' overall quality for business and developer readers"}}

Rubric:
{rubric}

Business reader answers (from the spec alone) and golden answers:
{reader}

Artifacts:
{artifacts}
"""


def _call_claude(prompt: str, model: str, timeout_s: int) -> str:
    with tempfile.TemporaryDirectory() as empty_dir:
        proc = subprocess.run(
            ["claude", "-p", prompt, "--output-format", "json", "--model", model,
             "--setting-sources", "project,local", "--no-session-persistence"],
            cwd=empty_dir, capture_output=True, text=True, timeout=timeout_s, stdin=subprocess.DEVNULL,
        )
    if proc.returncode != 0:
        raise RuntimeError(f"judge call failed ({proc.returncode}): {proc.stderr[-500:]}")
    return str(json.loads(proc.stdout).get("result", ""))


def _extract_json(text: str) -> Dict:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"no JSON in judge output: {text[:300]}")
    return json.loads(match.group(0))


def _reader_answers(data: Dict, count: int) -> List[str]:
    """Answers in question order; a missing answer stays empty rather than shifting the rest."""
    raw = data.get("answers", {})
    if isinstance(raw, list):
        raw = {str(i): a for i, a in enumerate(raw, 1)}
    return [str(raw.get(str(i), "")).strip() for i in range(1, count + 1)]


# Graded for every scenario: content a business-facing spec should never contain.
GENERIC_MUST_NOT_INVENT = [
    {"id": "G1", "text": "The spec describes itself rather than the change: how it was produced, "
                         "that it is provisional, or what it does not authorize or approve."},
    {"id": "G2", "text": "The spec's business sections describe internal mechanisms, such as reserved "
                         "identifiers, retry or locking mechanics, save ordering or processing order, "
                         "instead of outcomes users notice."},
]


def _rubric_items(rubric: Dict, revised: bool) -> Dict[str, List[Dict]]:
    keys = ["must_capture", "must_raise", "must_not_invent", "expected_technical_impact"]
    if revised:
        keys.append("revision")
    items = {k: rubric.get(k, []) for k in keys if rubric.get(k)}
    items["must_not_invent"] = list(items.get("must_not_invent", [])) + GENERIC_MUST_NOT_INVENT
    return items


def verify(grades: Dict, artifacts: Dict[str, str]) -> Dict:
    """Downgrade any verdict whose quote is not found in the artifact it names.

    The artifact must exist; there is no fallback to searching other artifacts.
    """
    for item in grades.get("items", []):
        if item.get("verdict") in QUOTED_VERDICTS:
            source = artifacts.get(item.get("artifact", ""))
            if source is None or not checks.quote_found(item.get("quote", ""), [source]):
                item["claimed_verdict"] = item["verdict"]
                item["verdict"] = "unsupported"
    return grades


def validate(grades: Dict, rubric_items: Dict[str, List[Dict]], question_count: int) -> Dict:
    """Make the grading complete and well-formed, recording every problem.

    Missing items/questions are added as "ungraded"; unknown, duplicate, or invalid-verdict
    entries are recorded and dropped or marked "invalid". `complete` is False on any problem.
    """
    problems: List[str] = []
    expected = {
        item["id"]: (INVENTION_VERDICTS if section == "must_not_invent" else ITEM_VERDICTS)
        for section, items in rubric_items.items() for item in items
    }
    kept: Dict[str, Dict] = {}
    for item in grades.get("items", []) if isinstance(grades.get("items"), list) else []:
        item_id = item.get("id") if isinstance(item, dict) else None
        if item_id not in expected:
            problems.append(f"unexpected item {item_id!r}")
        elif item_id in kept:
            problems.append(f"duplicate item {item_id}")
        else:
            if item.get("verdict") not in expected[item_id]:
                problems.append(f"invalid verdict {item.get('verdict')!r} for {item_id}")
                item = dict(item, claimed_verdict=item.get("verdict"), verdict="invalid")
            kept[item_id] = item
    for item_id in expected:
        if item_id not in kept:
            problems.append(f"ungraded item {item_id}")
            kept[item_id] = {"id": item_id, "verdict": "ungraded", "artifact": "", "quote": "",
                             "reason": "judge returned no grade"}
    grades["items"] = [kept[i] for i in expected]

    reader: Dict[int, Dict] = {}
    for grade in grades.get("reader", []) if isinstance(grades.get("reader"), list) else []:
        q = grade.get("q") if isinstance(grade, dict) else None
        if not isinstance(q, int) or not 1 <= q <= question_count:
            problems.append(f"unexpected reader question {q!r}")
        elif q in reader:
            problems.append(f"duplicate reader question {q}")
        else:
            if grade.get("verdict") not in READER_VERDICTS:
                problems.append(f"invalid reader verdict {grade.get('verdict')!r} for Q{q}")
                grade = dict(grade, claimed_verdict=grade.get("verdict"), verdict="invalid")
            reader[q] = grade
    for q in range(1, question_count + 1):
        if q not in reader:
            problems.append(f"ungraded reader question {q}")
            reader[q] = {"q": q, "verdict": "ungraded", "reason": "judge returned no grade"}
    grades["reader"] = [reader[q] for q in range(1, question_count + 1)]

    grades["complete"] = not problems
    grades["validation_problems"] = problems
    return grades


def judge_run(artifacts: Dict[str, str], rubric: Dict, model: str,
              timeout_s: int = 900, call=_call_claude) -> Dict:
    revised = "spec_initial" in artifacts
    questions = rubric.get("business_reader", [])
    reader_prompt = READER_PROMPT.format(
        count=len(questions),
        questions="\n".join(f"{i}. {q['q']}" for i, q in enumerate(questions, 1)),
        document=checks.business_layer(artifacts["spec"]),
    )
    reader: List[str] = []
    for _ in range(2):  # one retry when the reader skips a question
        reader = _reader_answers(_extract_json(call(reader_prompt, model, timeout_s)), len(questions))
        if all(reader):
            break

    reader_block = "\n".join(
        f"Q{i}: {q['q']}\n  reader: {reader[i - 1] or 'no answer'}\n  golden: {q['golden']}"
        for i, q in enumerate(questions, 1)
    )
    artifact_block = "\n\n".join(
        f"=== {name} ===\n{text[:MAX_ARTIFACT_CHARS]}" for name, text in artifacts.items()
    )
    rubric_items = _rubric_items(rubric, revised)
    grades = _extract_json(call(RUBRIC_PROMPT.format(
        artifact_names=", ".join(artifacts),
        rubric=json.dumps(rubric_items, indent=2),
        reader=reader_block, artifacts=artifact_block), model, timeout_s))
    # Validate the judge's own output first; quote verification then downgrades unsupported verdicts.
    grades = verify(validate(grades, rubric_items, len(questions)), artifacts)
    grades["reader_answers"] = reader
    grades["model"] = model
    return grades
