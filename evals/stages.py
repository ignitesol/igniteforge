"""Stage definitions: which skill each stage applies and the prompt that triggers it."""

from typing import Dict, Optional

PREAMBLE = """This is a non-interactive evaluation run. Nobody can answer questions: where the skill says to ask the user, record the question the way the skill instructs and continue. Create or edit documents only under docs/ai-sdlc/; do not change application code, tests, or configuration. Today's date is {date}.
"""

# stage -> (skill, Artifact Plan folder that gates it or None, task)
STAGES: Dict[str, Dict[str, Optional[str]]] = {
    "spec": {
        "skill": "ai-sdlc-spec-author",
        "gate": None,
        "task": "Write a feature spec for this request:\n\n{request}",
    },
    "revise": {
        "skill": "ai-sdlc-spec-author",
        "gate": None,
        "task": "Revise the existing spec in docs/ai-sdlc/01-specs/ using these stakeholder answers:\n\n{answers}",
    },
    "design": {
        "skill": "ai-sdlc-design-author",
        "gate": "02-designs/",
        "task": "Write the technical design for the feature specified in {spec_path}.",
    },
    "tasks": {
        "skill": "ai-sdlc-implementation-planner",
        "gate": "03-tasks/",
        "task": "Write the implementation task plan for the feature specified in {spec_path}.",
    },
    "test-plan": {
        "skill": "ai-sdlc-test-strategy",
        "gate": "04-test-plans/",
        "task": "Write the test plan for the feature specified in {spec_path}.",
    },
}

ORDER = list(STAGES)
SKILLS = sorted({s["skill"] for s in STAGES.values()})


def build_prompt(stage: str, *, date: str, request: str = "", answers: str = "", spec_path: str = "") -> str:
    definition = STAGES[stage]
    skill = definition["skill"]
    task = definition["task"].format(request=request.strip(), answers=answers.strip(), spec_path=spec_path)
    return (
        PREAMBLE.format(date=date)
        + f"\nI confirm: apply the `{skill}` skill (its SKILL.md is in this repository's skills folder) for this task.\n\n"
        + task
        + "\n"
    )
