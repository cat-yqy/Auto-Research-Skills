"""Validate handoffs whose contents determine a workflow branch."""

from evidence import (
    check_citations,
    check_figures,
    read_json,
    require_text,
    rows,
    summarize,
)
from stages import outputs


def unique_records(path, fields):
    result = {}
    for number, row in rows(path):
        require_text(row, ("id", *fields), f"{path}:{number}")
        if row["id"] in result:
            raise ValueError(f"{path}:{number}: duplicate id {row['id']}")
        result[row["id"]] = row
    return result


def check_stage(root, state, number, folder, inputs):
    for name in outputs(number, state):
        path = folder / name
        if name.endswith("/"):
            if not path.is_dir() or not any(p.is_file() and p.stat().st_size for p in path.rglob("*")):
                raise ValueError(f"Missing or empty directory: {path}")
        elif not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or empty file: {path}")
        elif path.suffix == ".json":
            if not isinstance(read_json(path), (dict, list)):
                raise ValueError(f"{path}: expected a JSON object or array")
        elif path.suffix == ".jsonl":
            if not list(rows(path)):
                raise ValueError(f"{path}: empty JSONL")
        elif not path.read_text(encoding="utf-8").strip():
            raise ValueError(f"{path}: blank text")

    if number == 4:
        unique_records(folder / "candidates.jsonl", ("title", "source"))
    elif number == 5:
        candidates = unique_records(inputs[4] / "candidates.jsonl", ())
        screened = unique_records(folder / "screening.jsonl", ("decision", "reason"))
        selected = unique_records(folder / "shortlist.jsonl", ())
        if screened.keys() != candidates.keys():
            raise ValueError("The screening log must account for every candidate ID once")
        if any(row["decision"] not in ("include", "exclude") for row in screened.values()):
            raise ValueError("Screening decisions must be include or exclude")
        if selected.keys() != {k for k, row in screened.items() if row["decision"] == "include"}:
            raise ValueError("The shortlist must match the included IDs")
    elif number == 12:
        if state["study"] == "empirical":
            summarize(root, [folder / "runs/measurements.jsonl"])
        else:
            records = unique_records(
                folder / "evidence.jsonl", ("claim", "source", "locator", "status")
            )
            if not any(r["status"] == "checked" for r in records.values()):
                raise ValueError("No checked documentary evidence")
    elif number == 14:
        if state["study"] == "empirical":
            summary = read_json(folder / "experiment_summary.json")
            ledgers = summary.get("ledgers")
            if not isinstance(ledgers, list) or not ledgers:
                raise ValueError("Build experiment_summary.json with evidence.py metrics")
            paths = [(root / name).resolve() for name in ledgers]
            if any(not any(path.is_relative_to(inputs[n]) for n in (12, 13)) for path in paths):
                raise ValueError("Use only the accepted stage 12/13 attempts for the analysis")
            if summarize(root, paths) != summary:
                raise ValueError(
                    "Summary differs from the recorded measurements. Rebuild with evidence.py metrics."
                )
        else:
            records = unique_records(inputs[12] / "evidence.jsonl", ("status",))
            supplement = inputs[13] / "evidence.jsonl"
            if supplement.exists():
                additions = unique_records(supplement, ("claim", "source", "locator", "status"))
                if additions.keys() & records.keys():
                    raise ValueError("Use distinct IDs for additional stage 13 evidence")
                records.update(additions)
            checked = {k for k, row in records.items() if row["status"] == "checked"}
            links = read_json(folder / "evidence_map.json").get("links")
            if not isinstance(links, list) or not links:
                raise ValueError("evidence_map.json needs findings linked to checked evidence")
            for link in links:
                require_text(link, ("finding",), "links")
                ids = link.get("evidence_ids")
                if not isinstance(ids, list) or not ids or not set(ids) <= checked:
                    raise ValueError("Every finding needs checked evidence IDs from stage 12")
    elif number == 15:
        decision = read_json(folder / "decision_structured.json").get("decision")
        if decision not in ("PROCEED", "REFINE", "PIVOT"):
            raise ValueError("Expected PROCEED, REFINE or PIVOT in decision_structured.json")
        return decision
    elif number in (17, 19):
        unique_records(folder / "claims.jsonl", ("claim", "source", "locator"))
    elif number == 20:
        report = read_json(folder / "quality_report.json")
        score = report.get("score_1_to_10")
        if type(score) not in (int, float) or not state["quality_threshold"] <= score <= 10:
            raise ValueError(
                "Quality score missing or below the run threshold. Revise or reject this gate."
            )
        if report.get("verdict") != "pass" or report.get("blocking_issues") != []:
            raise ValueError("Quality gate requires a passing verdict and no open blocking issues")
    elif number == 23:
        check_figures(folder)
        check_citations(
            folder / "paper_final_verified.md",
            folder / "references_verified.bib",
            folder / "verification_report.json",
            inputs[22] / "references.bib",
            inputs[22] / "paper_final.md",
        )
    return None
