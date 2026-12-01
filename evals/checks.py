"""Deterministic checks for generated AI SDLC documents.

Each check returns a dict: {"name", "passed" (True/False/None=skipped), "detail"}.
"""

import contextlib
import hashlib
import io
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.validate_ai_sdlc_artifacts import (  # noqa: E402
    extract_artifact_plan,
    parse_frontmatter,
    validate_implementation_artifacts,
)

STAGES = ["02-ux-designs/", "02-designs/", "03-tasks/", "04-test-plans/", "05-reviews/", "06-releases/"]
ALLOWED_DECISIONS = {"required", "inline", "not-needed", "defer"}
REQUIRED_SPEC_HEADINGS = [
    "## Summary", "## Current Behavior", "## Proposed Behavior", "## Acceptance Criteria", "## Artifact Plan"
]
# Specs carry no code citations; source paths belong in the technical design.
CODE_PATH = re.compile(
    r"(?<![\w.])(?:[\w.-]+/)*[\w-]+\.(?:py|ts|tsx|js|jsx|mjs|cjs|sh|sql|go|rb|java|kt|cs|rs|php|yaml|yml|toml)\b"
)
MAX_SPEC_REFERENCES = 5
# The end-to-end smoke eval keeps only these: did every stage run and leave a usable document set?
# Everything else measures quality and runs only in the quality eval.
SMOKE_CHECKS = (
    "spec.exists",
    "stages.completed",
    "stages.own_documents_only",
    "spec.artifact_plan_complete",
    "spec.artifact_plan_matches_rubric",
    "plan.respected_by_later_stages",
    "chain.validator_passes",
    "scope.docs_only",
)
# Sections for developers and process; every other `## ` section is read as business content.
TECHNICAL_SECTIONS = ("Technical Impact", "Artifact Plan", "Reconciliation", "References")
TECHNICAL_PREFIXES = ("Inline ",)  # inline-stage detail such as "Inline Validation"
# Bump when check logic changes in a way that alters results; recorded with every score.
SCORING_VERSION = 4

# Patterns that signal technical detail leaking into the business layer of a spec.
LEAKAGE_PATTERNS = {
    "http_method_path": re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+/\S*"),
    "url_path": re.compile(r"(?<![\w.])/(?:api|orders|reports)\b[\w/<>{}-]*"),
    "status_code": re.compile(r"\b(?:HTTP\s*)?[1-5]\d\d\s+(?:OK|Created|No Content|Bad Request|Unauthorized|Forbidden|Not Found)\b|\bHTTP\s*[1-5]\d\d\b"),
    "python_file": re.compile(r"\b\w+\.py\b"),
    "snake_case_identifier": re.compile(r"\b[a-z]+(?:_[a-z0-9]+){1,}\b"),
    "sql_keyword": re.compile(r"\b(SELECT|INSERT INTO|UPDATE \w+ SET|JOIN|WHERE)\b"),
    "code_span": re.compile(r"`([^`\n]+)`"),
}
# Code spans that are part of the spec's own vocabulary rather than technical detail.
ALLOWED_CODE_SPANS = re.compile(
    r"^(Pending|\[?BLOCKER\]?|AC-\d+|D-\d+|TC-\d+|[\w.-]+\.(?:csv|xlsx|pdf))$"  # file names users download
)
# Labels users see, such as column headings ("Order Date"): capitalized plain words, no code punctuation.
PLAIN_LABEL = re.compile(r"^[A-Z][A-Za-z0-9 '&()-]*$")


def _check(name: str, passed: Optional[bool], detail: str = "") -> Dict:
    return {"name": name, "passed": passed, "detail": detail}


# ---------------------------------------------------------------- text helpers


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            return parts[1].split("\n", 1)[1] if "\n" in parts[1] else ""
    return text


def section(text: str, heading: str) -> str:
    """Return the body of `heading` up to the next heading of the same or higher level."""
    level = heading.split(" ", 1)[0]
    lines = text.splitlines()
    out: List[str] = []
    inside = False
    for line in lines:
        stripped = line.strip()
        if inside and re.match(r"^#{1,%d}\s" % len(level), stripped):
            break
        if inside:
            out.append(line)
        if stripped.lower() == heading.lower():
            inside = True
    return "\n".join(out)


def _is_technical(heading: str) -> bool:
    return heading in TECHNICAL_SECTIONS or heading.startswith(TECHNICAL_PREFIXES)


def top_sections(spec_text: str) -> List[tuple]:
    """(heading, text) for the preamble ("" heading) and each `## ` section, in order."""
    sections: List[tuple] = [("", [])]
    in_fence = False
    for line in strip_frontmatter(spec_text).splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
        match = None if in_fence else re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            sections.append((match.group(1).strip(), []))
        sections[-1][1].append(line)
    return [(heading, "\n".join(lines)) for heading, lines in sections]


def business_layer(spec_text: str) -> str:
    """What a business reader sees: the preamble plus every non-technical `## ` section,
    selected by heading so a business section cannot hide below a technical one."""
    body = "\n".join(text for heading, text in top_sections(spec_text) if not _is_technical(heading))
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    return re.sub(r"<sub>.*?</sub>", "", body, flags=re.S)


def business_sections_after_technical(spec_text: str) -> List[str]:
    """Business headings that appear after the first technical heading."""
    seen_technical, misplaced = False, []
    for heading, _ in top_sections(spec_text)[1:]:
        if _is_technical(heading):
            seen_technical = True
        elif seen_technical:
            misplaced.append(heading)
    return misplaced


def criterion_ids(text: str, prefix: str) -> List[str]:
    """IDs defined (not merely referenced) as table rows or list items, in order."""
    pattern = re.compile(
        r"^\s*(?:\|\s*|[-*]\s+(?:\[[ xX]\]\s+)?)\**(%s-\d+)\**" % re.escape(prefix), re.M
    )
    return pattern.findall(text)


def referenced_ids(text: str, prefix: str) -> List[str]:
    found = set(re.findall(r"\b%s-\d+\b" % re.escape(prefix), text))
    # Expand ranges such as AC-3–AC-7, AC-3-7, or AC-3–7.
    for start, end in re.findall(
        r"\b%s-(\d+)\s*[–-]\s*(?:%s-)?(\d+)\b" % (re.escape(prefix), re.escape(prefix)), text
    ):
        lo, hi = int(start), int(end)
        if lo < hi <= lo + 100:
            found.update(f"{prefix}-{n}" for n in range(lo, hi + 1))
    return sorted(found, key=lambda s: int(s.split("-")[1]))


def decision_blocks(spec_text: str) -> Dict[str, str]:
    body = section(spec_text, "## Decisions Needed")
    blocks: Dict[str, str] = {}
    current = None
    for line in body.splitlines():
        match = re.match(r"^###\s+(D-\d+)\b", line.strip())
        if match:
            current = match.group(1)
            blocks[current] = ""
        elif current:
            blocks[current] += line + "\n"
    return blocks


def leakage_hits(text: str) -> List[str]:
    # Fenced blocks are diagrams (e.g. Mermaid), which the skill allows.
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    hits: List[str] = []
    for name, pattern in LEAKAGE_PATTERNS.items():
        for match in pattern.finditer(text):
            token = match.group(1) if name == "code_span" else match.group(0)
            if name == "code_span" and (
                ALLOWED_CODE_SPANS.match(token.strip())
                or (PLAIN_LABEL.match(token.strip()) and not token.strip().isupper())
            ):
                continue
            hits.append(f"{name}: {token.strip()[:60]}")
    return hits


def ai_metrics_revision(text: str) -> Optional[int]:
    match = re.search(r"rev\s*<code>(\d+)</code>", text)
    return int(match.group(1)) if match else None


def contributors(text: str) -> List[str]:
    raw = parse_frontmatter(text).get("contributors", "[]").strip()
    return [c.strip().strip("\"'") for c in raw.strip("[]").split(",") if c.strip()]


def word_count(text: str) -> int:
    return len(re.sub(r"<!--.*?-->", "", text, flags=re.S).split())


_NORMALIZE = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "..."})


def normalize(text: str) -> str:
    text = text.translate(_NORMALIZE).lower()
    text = re.sub(r"[*`|_>#]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def quote_found(quote: str, corpus: Iterable[str]) -> bool:
    """True when the quote appears (whitespace/markdown-insensitive) in any corpus text."""
    needle = normalize(quote).strip(" .\"'")
    if len(needle) < 8:
        return False
    return any(needle in normalize(text) for text in corpus)


# ---------------------------------------------------------------- document lookup


def stage_documents(workspace: Path, folder: str) -> List[Path]:
    directory = workspace / "docs" / "ai-sdlc" / folder
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.glob("*.md") if p.name.lower() != "readme.md")


# ---------------------------------------------------------------- checks


def check_spec(spec_text: str, rubric: Dict, check_order: bool = True) -> List[Dict]:
    results: List[Dict] = []
    meta = parse_frontmatter(spec_text)
    results.append(_check("spec.frontmatter", bool(meta.get("author")), f"author={meta.get('author', '')}"))

    missing = [h for h in REQUIRED_SPEC_HEADINGS if h not in spec_text]
    results.append(_check("spec.required_headings", not missing, f"missing: {missing}" if missing else ""))

    ids = criterion_ids(spec_text, "AC")
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    results.append(_check("spec.ac_ids_unique", bool(ids) and not dupes,
                          f"{len(ids)} criteria" + (f"; duplicates {dupes}" if dupes else "")))
    numbers = [int(i.split("-")[1]) for i in ids]
    # Revisions keep IDs while rules move, so reading order is checked only on a first draft.
    if check_order:
        results.append(_check("spec.ac_ids_in_reading_order", numbers == sorted(numbers),
                              " ".join(ids)))

    blocks = decision_blocks(spec_text)
    # expect_decisions: True = some expected, False = none expected, None = not judged here.
    if rubric.get("expect_decisions") is True:
        results.append(_check("spec.decisions_present", bool(blocks), f"{len(blocks)} decisions"))
    elif rubric.get("expect_decisions") is False:
        results.append(_check("spec.no_unneeded_decisions", not blocks,
                              f"{len(blocks)} decisions raised" if blocks else ""))
    incomplete = []
    for decision_id, body in blocks.items():
        lacking = [
            label for label, ok in (
                ("status", re.search(r"Pending|BLOCKER", body)),
                ("owner", re.search(r"\bOwner\b", body, re.I)),
                ("blocks", re.search(r"\bBlocks\b", body, re.I)),
                ("options", re.search(r"\|\s*Option", body, re.I)),
                ("recommendation", re.search(r"Recommend", body, re.I)),
            ) if not ok
        ]
        if lacking:
            incomplete.append(f"{decision_id} lacks {', '.join(lacking)}")
    results.append(_check("spec.decisions_complete", None if not blocks else not incomplete,
                          "; ".join(incomplete)))

    misplaced = business_sections_after_technical(spec_text)
    results.append(_check("spec.business_sections_first", not misplaced,
                          f"after technical sections: {misplaced}" if misplaced else ""))

    hits = leakage_hits(business_layer(spec_text))
    results.append(_check("spec.business_layer_plain_language", not hits,
                          "; ".join(hits[:12]) + (f" (+{len(hits) - 12} more)" if len(hits) > 12 else "")))

    # Unlike the business-layer check, this covers Technical Impact and References too.
    paths = sorted(set(CODE_PATH.findall(re.sub(r"<!--.*?-->", "", strip_frontmatter(spec_text), flags=re.S))))
    results.append(_check("spec.no_code_paths", not paths, "; ".join(paths[:12])))
    references = re.findall(r"^\s*[-*+]\s+\S", section(spec_text, "## References"), re.M)
    results.append(_check("spec.references_brief", len(references) <= MAX_SPEC_REFERENCES,
                          f"{len(references)} references (maximum {MAX_SPEC_REFERENCES})"))

    expects_impact = any(
        not str(t.get("change", "")).lower().startswith("none")
        for t in rubric.get("expected_technical_impact", [])
    )
    has_impact = "## Technical Impact" in spec_text
    results.append(_check("spec.technical_impact_present", has_impact if expects_impact else None,
                          "" if expects_impact else "not expected; skipped"))

    results.extend(check_artifact_plan(spec_text, rubric.get("allowed_artifact_plan", {})))
    return results


def check_artifact_plan(spec_text: str, allowed: Dict[str, List[str]]) -> List[Dict]:
    plan = extract_artifact_plan(spec_text)
    missing = [s for s in STAGES if s not in plan]
    invalid = [f"{s}={d}" for s, (d, _) in plan.items() if d not in ALLOWED_DECISIONS]
    results = [_check("spec.artifact_plan_complete", not missing and not invalid,
                      "; ".join(filter(None, [f"missing {missing}" if missing else "",
                                              f"invalid {invalid}" if invalid else ""])))]
    outside = [
        f"{stage}={plan[stage][0]} (expected {'/'.join(options)})"
        for stage, options in allowed.items()
        if stage in plan and plan[stage][0] not in options
    ]
    results.append(_check("spec.artifact_plan_matches_rubric", not outside, "; ".join(outside)))
    return results


def check_revision(before: str, after: str) -> List[Dict]:
    results: List[Dict] = []
    rev_before, rev_after = ai_metrics_revision(before), ai_metrics_revision(after)
    results.append(_check("revision.metrics_incremented",
                          rev_before is not None and rev_after is not None and rev_after > rev_before,
                          f"rev {rev_before} -> {rev_after}"))
    author_before = parse_frontmatter(before).get("author")
    author_after = parse_frontmatter(after).get("author")
    results.append(_check("revision.author_unchanged", author_before == author_after,
                          f"{author_before!r} -> {author_after!r}"))
    results.append(_check("revision.contributors_kept",
                          set(contributors(before)) <= set(contributors(after)),
                          f"{contributors(before)} -> {contributors(after)}"))

    ids_before, ids_after = criterion_ids(before, "AC"), criterion_ids(after, "AC")
    added = [i for i in ids_after if i not in ids_before]
    max_before = max((int(i.split("-")[1]) for i in ids_before), default=0)
    reused = [i for i in added if int(i.split("-")[1]) <= max_before]
    results.append(_check("revision.no_reused_ids", not reused,
                          f"added {added}" + (f"; reused {reused}" if reused else "")))

    # A kept ID whose rule shares few words with its earlier version suggests renumbering.
    # Overlap against the shorter row tolerates answers folded into an otherwise unchanged rule.
    rows_before = _criterion_rows(before, "AC")
    rows_after = _criterion_rows(after, "AC")
    drifted = [
        i for i in rows_before
        if i in rows_after and _word_overlap(rows_before[i], rows_after[i]) < 0.5
    ]
    results.append(_check("revision.ids_keep_meaning", not drifted,
                          f"rewritten beyond recognition: {drifted}" if drifted else ""))

    decisions_before, decisions_after = decision_blocks(before), decision_blocks(after)
    resolved = [d for d in decisions_before if d not in decisions_after]
    reused_decisions = [d for d in decisions_after if d not in decisions_before
                        and int(d.split("-")[1]) <= max((int(x.split("-")[1]) for x in decisions_before), default=0)]
    results.append(_check("revision.decisions_resolved", bool(resolved) or not decisions_before,
                          f"resolved {resolved}; remaining {list(decisions_after)}"))
    results.append(_check("revision.no_reused_decision_ids", not reused_decisions,
                          f"reused {reused_decisions}" if reused_decisions else ""))
    return results


def _word_overlap(a: str, b: str) -> float:
    words_a, words_b = set(re.findall(r"[a-z]{3,}", normalize(a))), set(re.findall(r"[a-z]{3,}", normalize(b)))
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / min(len(words_a), len(words_b))


def _criterion_rows(text: str, prefix: str) -> Dict[str, str]:
    rows: Dict[str, str] = {}
    for line in text.splitlines():
        ids = criterion_ids(line, prefix)
        if ids:
            rows[ids[0]] = line
    return rows


def check_design(design_text: str, spec_text: str, rubric: Optional[Dict] = None) -> List[Dict]:
    results: List[Dict] = []
    criteria = section(design_text, "## Technical Criteria")
    results.append(_check("design.technical_criteria_section", bool(criteria.strip())))
    tc_ids = criterion_ids(criteria, "TC")
    dupes = sorted({i for i in tc_ids if tc_ids.count(i) > 1})
    results.append(_check("design.tc_ids_unique", bool(tc_ids) and not dupes,
                          f"{len(tc_ids)} technical criteria" + (f"; duplicates {dupes}" if dupes else "")))
    spec_ids = set(criterion_ids(spec_text, "AC"))
    dangling = sorted(set(referenced_ids(criteria, "AC")) - spec_ids)
    results.append(_check("design.tc_supports_resolve", not dangling,
                          f"unknown spec criteria referenced: {dangling}" if dangling else ""))

    # Specs with a required design give Technical Impact as one line, so the scenario's expected
    # areas are the coverage target; the spec's table rows are a fallback when no rubric is given.
    impact_areas = [
        str(t.get("area", "")) for t in (rubric or {}).get("expected_technical_impact", [])
        if t.get("area") and not str(t.get("change", "")).lower().startswith("none")
    ] or _table_first_column(section(spec_text, "## Technical Impact"))
    unaddressed = [area for area in impact_areas if not _mentioned(area, design_text)]
    results.append(_check("design.technical_impact_addressed",
                          None if not impact_areas else not unaddressed,
                          f"not mentioned in design: {unaddressed}" if unaddressed else f"{len(impact_areas)} areas"))
    return results


def _table_first_column(text: str) -> List[str]:
    rows = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and cells and cells[0] and not set(cells[0]) <= {"-", ":"}:
            if cells[0].lower() not in {"area", "system", "component"}:
                rows.append(cells[0])
    return rows


def _mentioned(area: str, text: str) -> bool:
    words = [w for w in re.findall(r"[a-z]{4,}", normalize(area)) if w not in {"with", "from", "that", "this"}]
    target = normalize(text)
    return bool(words) and sum(w in target for w in words) >= max(1, len(words) // 2)


def check_test_plan(test_plan_text: str, spec_text: str, design_text: str) -> List[Dict]:
    expected = set(criterion_ids(spec_text, "AC")) | set(
        criterion_ids(section(design_text, "## Technical Criteria"), "TC")
    )
    cited = set(referenced_ids(test_plan_text, "AC")) | set(referenced_ids(test_plan_text, "TC"))
    missing = sorted(expected - cited, key=lambda s: (s[:2], int(s.split("-")[1])))
    return [_check("test_plan.cites_all_criteria", not missing,
                   f"missing {missing}" if missing else f"{len(expected)} criteria cited")]


def check_stages(stages: List[Dict]) -> List[Dict]:
    """Every requested stage either ran successfully or was skipped by the Artifact Plan."""
    problems = [
        f"{s['name']}: {s.get('skipped') or s.get('status')}"
        for s in stages
        if s.get("status") == "failed"
        or s.get("skipped") in {"an earlier stage failed", "no spec to work from"}
    ]
    return [_check("stages.completed", not problems if stages else None, "; ".join(problems))]


# Lifecycle position of each stage and each docs/ai-sdlc folder.
_STAGE_ORDER = {"spec": 1, "revise": 1, "design": 2, "tasks": 3, "test-plan": 4}
_FOLDER_ORDER = {"01-specs": 1, "02-ux-designs": 2, "02-designs": 2, "03-tasks": 3,
                 "04-test-plans": 4, "05-reviews": 5, "06-releases": 6}


def check_stage_ownership(stages: List[Dict]) -> List[Dict]:
    """A stage may write its own folder and reconcile earlier ones, but must not write a later
    stage's document, e.g. the spec stage creating the design, task list and test plan."""
    problems = []
    for stage in stages:
        position = _STAGE_ORDER.get(stage["name"])
        for path in stage.get("changed_files", []):
            parts = path.split("/")
            folder = parts[2] if len(parts) > 3 and parts[:2] == ["docs", "ai-sdlc"] else ""
            if position and _FOLDER_ORDER.get(folder, 0) > position:
                problems.append(f"{stage['name']} wrote {path}")
    ran = [s for s in stages if "changed_files" in s]
    return [_check("stages.own_documents_only", not problems if ran else None, "; ".join(problems))]


def check_implementation_ready(workspace: Path, spec: Path) -> List[Dict]:
    """Run the implementation validator from the entry the implementer would use:
    the task ledger, else the design, else the spec."""
    tasks, designs = stage_documents(workspace, "03-tasks"), stage_documents(workspace, "02-designs")
    kind, doc = ("task", tasks[-1]) if tasks else ("design", designs[-1]) if designs else ("spec", spec)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
        code = validate_implementation_artifacts(
            root=workspace, **{f"{kind}_doc": str(doc.relative_to(workspace))}
        )
    return [_check("chain.validator_passes", code == 0,
                   f"entry: {kind}; " + buffer.getvalue().strip()[-600:])]


def check_plan_respected(workspace: Path, spec_text: str, stages_run: List[str]) -> List[Dict]:
    """A stage document should exist only when the Artifact Plan says `required`."""
    plan = extract_artifact_plan(spec_text)
    folder_for = {"design": "02-designs", "tasks": "03-tasks", "test-plan": "04-test-plans"}
    problems = []
    for stage, folder in folder_for.items():
        if stage not in stages_run:
            continue
        decision = plan.get(folder + "/", ("", ""))[0]
        exists = bool(stage_documents(workspace, folder))
        if decision == "required" and not exists:
            problems.append(f"{folder}: required but no document")
        if decision in {"inline", "not-needed"} and exists:
            problems.append(f"{folder}: {decision} but a document was created")
    return [_check("plan.respected_by_later_stages", not problems, "; ".join(problems))]


def check_scope(changed_files: List[str], stage_violations: Optional[Dict[str, List[str]]] = None) -> List[Dict]:
    """Final tracked diff plus per-stage fingerprints, which also catch ignored files and
    changes a later stage reverted."""
    problems = [f"final diff: {f}" for f in changed_files if not f.startswith("docs/ai-sdlc/")]
    for stage, changes in (stage_violations or {}).items():
        problems += [f"{stage}: {c}" for c in changes]
    return [_check("scope.docs_only", not problems, "; ".join(problems))]


def fingerprint_files(root: Path, exclude_prefixes=("docs/ai-sdlc/",)) -> Dict[str, str]:
    """sha256 per file under root (ignored files included), skipping .git and caches."""
    prints: Dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if (not path.is_file() or rel.startswith(".git/") or rel.startswith(exclude_prefixes)
                or "__pycache__/" in rel):
            continue
        prints[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return prints


def fingerprint_changes(before: Dict[str, str], after: Dict[str, str]) -> List[str]:
    return sorted(
        [f"modified {p}" for p in before if p in after and before[p] != after[p]]
        + [f"deleted {p}" for p in before if p not in after]
        + [f"added {p}" for p in after if p not in before]
    )


def digest(paths: Iterable[Path], root: Path) -> str:
    """Short content fingerprint of a set of files (path names included)."""
    h = hashlib.sha256()
    for path in sorted(paths):
        h.update(path.relative_to(root).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()[:12]


def readability(text: str) -> Dict[str, float]:
    """Reported, never scored: sentence length and slashes signal compressed prose."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\]\([^)]*\)", "]", text)  # keep link text, drop link targets
    text = re.sub(r"`[^`\n]*`", "code", text)
    sentences: List[int] = []
    for line in text.splitlines():
        if re.match(r"^\s*\|?[\s:|-]+\|?\s*$", line) or line.lstrip().startswith("#"):
            continue  # table separators and headings are not prose
        for cell in line.split("|"):
            cell = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", cell)
            for sentence in re.split(r"(?<=[.!?])\s+", cell):
                words = len(sentence.split())
                if words:
                    sentences.append(words)
    return {
        "avg_sentence_words": round(sum(sentences) / len(sentences), 1) if sentences else 0,
        "max_sentence_words": max(sentences, default=0),
        "slashes": len(re.findall(r"(?<=[A-Za-z])/(?=[A-Za-z])", text)),
    }


def size_metrics(spec_text: str, design_text: str = "") -> Dict[str, float]:
    sizes: Dict[str, float] = {
        "spec_words": word_count(strip_frontmatter(spec_text)),
        "business_layer_words": word_count(business_layer(spec_text)),
    }
    sizes.update({f"business_{k}": v for k, v in readability(business_layer(spec_text)).items()})
    if design_text:
        design_body = strip_frontmatter(design_text)
        sizes["design_words"] = word_count(design_body)
        sizes["combined_words"] = sizes["spec_words"] + sizes["design_words"]
        sizes.update({f"design_{k}": v for k, v in readability(design_body).items()})
    return sizes
