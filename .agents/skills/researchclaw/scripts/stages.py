"""Ordered stage contracts for the native Codex workflow."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    name: str
    phase: str
    skill: str
    inputs: tuple[int, ...]
    outputs: tuple[str, ...]


STAGES = {
    1: Stage("TOPIC_INIT", "A", "discovery", (), ("goal.md", "hardware_profile.json")),
    2: Stage("PROBLEM_DECOMPOSE", "A", "discovery", (1,), ("problem_tree.md",)),
    3: Stage(
        "SEARCH_STRATEGY",
        "B",
        "discovery",
        (1, 2),
        ("search_plan.yaml", "sources.json", "queries.json"),
    ),
    4: Stage("LITERATURE_COLLECT", "B", "discovery", (3,), ("candidates.jsonl",)),
    5: Stage("LITERATURE_SCREEN", "B", "discovery", (3, 4), ("shortlist.jsonl", "screening.jsonl")),
    6: Stage("KNOWLEDGE_EXTRACT", "B", "discovery", (4, 5), ("cards/",)),
    7: Stage("SYNTHESIS", "C", "discovery", (2, 6), ("synthesis.md",)),
    8: Stage("HYPOTHESIS_GEN", "C", "discovery", (4, 6, 7), ("hypotheses.md",)),
    9: Stage("EXPERIMENT_DESIGN", "D", "experiment", (1, 6, 8), ("exp_plan.yaml",)),
    10: Stage("CODE_GENERATION", "D", "experiment", (1, 9), ("experiment/", "experiment_spec.md")),
    11: Stage("RESOURCE_PLANNING", "D", "experiment", (1, 9, 10), ("schedule.json",)),
    12: Stage("EXPERIMENT_RUN", "E", "experiment", (9, 10, 11), ("runs/measurements.jsonl",)),
    13: Stage(
        "ITERATIVE_REFINE",
        "E",
        "experiment",
        (9, 10, 11, 12),
        ("refinement_log.json", "experiment_final/"),
    ),
    14: Stage(
        "RESULT_ANALYSIS", "F", "analysis", (8, 9, 12, 13), ("analysis.md", "experiment_summary.json")
    ),
    15: Stage(
        "RESEARCH_DECISION",
        "F",
        "analysis",
        (8, 9, 13, 14),
        ("decision.md", "decision_structured.json"),
    ),
    16: Stage("PAPER_OUTLINE", "G", "writing", (1, 6, 7, 14, 15), ("outline.md",)),
    17: Stage("PAPER_DRAFT", "G", "writing", (5, 6, 9, 13, 14, 16), ("paper_draft.md", "claims.jsonl")),
    18: Stage("PEER_REVIEW", "G", "writing", (9, 14, 17), ("reviews.md",)),
    19: Stage(
        "PAPER_REVISION",
        "G",
        "writing",
        (14, 17, 18),
        ("paper_revised.md", "response.md", "claims.jsonl"),
    ),
    20: Stage("QUALITY_GATE", "H", "release", (6, 9, 14, 18, 19), ("quality_report.json",)),
    21: Stage(
        "KNOWLEDGE_ARCHIVE",
        "H",
        "release",
        (9, 12, 13, 14, 15, 19, 20),
        ("archive.md", "bundle_index.json"),
    ),
    22: Stage(
        "EXPORT_PUBLISH",
        "H",
        "release",
        (6, 13, 19, 20, 21),
        ("paper_final.md", "references.bib", "code/"),
    ),
    23: Stage(
        "CITATION_VERIFY",
        "H",
        "release",
        (6, 19, 20, 22),
        ("verification_report.json", "references_verified.bib", "paper_final_verified.md"),
    ),
}

DOCUMENTARY_OUTPUTS = {
    10: ("protocol.md",),
    12: ("evidence.jsonl",),
    13: ("refinement_log.json", "protocol_final.md"),
    14: ("analysis.md", "evidence_map.json"),
    22: ("paper_final.md", "references.bib", "materials/"),
}

GATE_RETURNS = {5: 4, 9: 8, 20: 16}
REVIEW_MODES = {
    "gate-only": (5, 9, 20),
    "full-auto": (),
    # Union of upstream's static approval, pause-after and collaboration points.
    "co-pilot": (1, 2, 3, 5, 7, 8, 9, 10, 13, 15, 16, 17, 18, 20, 23),
    "checkpoint": (2, 6, 8, 11, 13, 15, 19, 23),
    "step-by-step": tuple(STAGES),
    "express": (8, 9, 20),
    "custom": (),
}


def outputs(number, run):
    if run["study"] == "documentary" and number in DOCUMENTARY_OUTPUTS:
        return DOCUMENTARY_OUTPUTS[number]
    if number == 10 and run["engine"] == "atomic":
        plan = "collider_plan.md" if run["profile"] == "hep_ph" else "execution_plan.md"
        return (plan, "experiment_spec.md")
    return STAGES[number].outputs
