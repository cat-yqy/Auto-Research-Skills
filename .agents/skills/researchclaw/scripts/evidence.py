"""Portable checks for measured observations and reconciled citation keys."""

import argparse
import json
import math
import re
import statistics
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as error:
            raise ValueError(f"{path}:{number}: {error}") from error
        if not isinstance(row, dict):
            raise TypeError(f"{path}:{number}: expected a JSON object")
        yield number, row


def require_text(row, fields, location):
    for field in fields:
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError(f"{location}: missing text field {field}")


GROUP_FIELDS = ("dataset", "split", "condition", "metric", "unit")


def json_measurement(data, locator, record):
    if locator.startswith("/"):
        fields = [f.replace("~1", "/").replace("~0", "~") for f in locator[1:].split("/")]
    else:
        fields = locator.split(".")
    try:
        for field in fields:
            if isinstance(data, list) and not field.isdecimal():
                raise ValueError("Invalid JSON array index")
            data = data[int(field)] if isinstance(data, list) else data[field]
    except (IndexError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{record}: missing raw JSON field {locator}") from error
    if type(data) not in (int, float) or not math.isfinite(data):
        raise ValueError(f"{record}: raw JSON field {locator} must be a finite number")
    return data


def summarize(root, ledgers):
    root = root.resolve()
    raw_json = lru_cache(maxsize=8)(read_json)
    groups = defaultdict(dict)
    excluded = []
    paths = []
    for ledger in ledgers:
        ledger = ledger.resolve()
        relative = ledger.relative_to(root).as_posix()
        if relative in paths:
            raise ValueError(f"Repeated ledger: {relative}")
        paths.append(relative)
        for number, row in rows(ledger):
            record = f"{relative}:{number}"
            if row.get("kind") not in ("measured", "simulated", "smoke"):
                raise ValueError(f"{record}: unknown kind")
            if row.get("status") not in ("ok", "partial", "failed"):
                raise ValueError(f"{record}: unknown status")
            if row["kind"] != "measured" or row["status"] != "ok":
                require_text(row, ("reason",), record)
                excluded.append(
                    {
                        "record": record,
                        "kind": row["kind"],
                        "status": row["status"],
                        "reason": row["reason"],
                    }
                )
                continue
            require_text(row, (*GROUP_FIELDS, "replicate", "source", "locator"), record)
            value = row.get("value")
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"{record}: expected a finite measured value")
            raw = (ledger.parent / row["source"]).resolve()
            if (
                Path(row["source"]).is_absolute()
                or not raw.is_relative_to(ledger.parent)
                or raw == ledger
                or not raw.is_file()
                or not raw.stat().st_size
            ):
                raise ValueError(
                    f"{record}: source must be a nonempty raw file beneath the ledger directory"
                )
            if (
                raw.suffix.lower() == ".json"
                and json_measurement(raw_json(raw), row["locator"], record) != value
            ):
                raise ValueError(f"{record}: ledger value differs from raw JSON at {row['locator']}")
            key = tuple(row[field] for field in GROUP_FIELDS)
            replicate = row["replicate"]
            if replicate in groups[key]:
                raise ValueError(f"{record}: duplicate observation for {key}, replicate {replicate}")
            groups[key][replicate] = {
                "replicate": replicate,
                "value": value,
                "record": record,
                "source": raw.relative_to(root).as_posix(),
                "locator": row["locator"],
            }
    if not groups:
        raise ValueError("No successful measured observations with raw evidence")
    results = []
    for key, observations in sorted(groups.items()):
        records = [observations[k] for k in sorted(observations)]
        values = [r["value"] for r in records]
        results.append(
            {
                **dict(zip(GROUP_FIELDS, key)),
                "n": len(values),
                "mean": statistics.mean(values),
                "sd": statistics.stdev(values) if len(values) > 1 else None,
                "observations": records,
            }
        )
    return {"ledgers": paths, "groups": results, "excluded": excluded}


# The package writes Pandoc bracket citations or standard LaTeX cite commands.
KEY = r"[A-Za-z0-9_][A-Za-z0-9_:.+/-]*"


def prose(text):
    text = re.sub(r"(?ms)^ *(\x60{3,}|~{3,})[^\n]*\n.*?^ *\1[ \t]*$", "", text)
    return re.sub(r"<!--.*?-->|(\x60+)[^\n]*?\1", "", text, flags=re.DOTALL)


def check_figures(folder):
    text = prose((folder / "paper_final_verified.md").read_text(encoding="utf-8"))
    for angled, plain in re.findall(r"!\[[^\]]*\]\(\s*(?:<([^>]+)>|([^)\s]+))", text):
        target = urlsplit(angled or plain)
        if target.scheme in ("http", "https", "data"):
            continue
        path = (folder / unquote(target.path)).resolve()
        if not path.is_relative_to(folder / "figures") or not path.is_file() or not path.stat().st_size:
            raise ValueError(
                f"Final Markdown image must resolve to a packaged file under figures/: {angled or plain}"
            )


def cite_keys(text):
    text = prose(text)
    found = set()
    for bracket in re.findall(r"\[([^\[\]]*)\]", text):
        found.update(re.findall(r"(?<![\w@])@(" + KEY + r")", bracket))
    for block in re.findall(
        r"\\(?:cite[pt]?|autocite|parencite|textcite)\*?(?:\[[^\]]*\])*\{([^}]+)\}", text
    ):
        found.update(part.strip() for part in block.split(","))
    return found


def bib_keys(path):
    keys = []
    for kind, key in re.findall(
        r"(?im)^\s*@([a-z]+)\s*[{(]\s*(" + KEY + r")\s*,", path.read_text(encoding="utf-8")
    ):
        if kind.lower() not in {"string", "comment", "preamble"}:
            keys.append(key)
    if len(keys) != len(set(keys)):
        raise ValueError(f"{path}: duplicate BibTeX key")
    return set(keys)


def check_citations(paper, bib, report, original_bib=None, original_paper=None):
    cited = cite_keys(paper.read_text(encoding="utf-8"))
    final = bib_keys(bib)
    if not cited or cited != final:
        raise ValueError(
            f"Citation mismatch: absent from BibTeX {sorted(cited - final)}, "
            f"uncited {sorted(final - cited)}. At least one cited work is required."
        )
    entries = read_json(report).get("entries")
    if not isinstance(entries, list):
        raise TypeError("verification_report.json needs an entries array")
    audit = {}
    for row in entries:
        if not isinstance(row, dict):
            raise TypeError("Invalid citation audit row")
        require_text(row, ("key", "action", "status"), report)
        key = row["key"]
        if key in audit:
            raise ValueError(f"Duplicate audit row: {key}")
        if row["action"] == "keep":
            require_text(row, ("record", "support"), key)
            if row["status"] != "verified":
                raise ValueError(f"{key}: retained citation lacks verified identity")
        elif row["action"] in ("remove", "replace"):
            require_text(row, ("reason",), key)
        else:
            raise ValueError(f"{key}: unknown citation action")
        audit[key] = row
    kept = {k for k, row in audit.items() if row["action"] == "keep"}
    if kept != final:
        raise ValueError(f"Audit keep decisions disagree with final references: {sorted(kept ^ final)}")
    original = bib_keys(original_bib) if original_bib else set()
    if original_paper:
        original |= cite_keys(original_paper.read_text(encoding="utf-8"))
    if missing := original - audit.keys():
        raise ValueError(f"Original keys missing from audit: {sorted(missing)}")
    return {"retained": len(final), "audited": len(audit)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    metrics = commands.add_parser(
        "metrics", help="Build an experiment_summary.json from selected ledgers"
    )
    metrics.add_argument(
        "--root", type=Path, required=True, help="Run directory, base for paths in the summary"
    )
    metrics.add_argument(
        "ledgers", type=Path, nargs="+", help="Ledger paths relative to the current directory"
    )
    citations = commands.add_parser(
        "citations", help="Check citations, final bibliography and verification decisions"
    )
    for name in ("paper", "bib", "report"):
        citations.add_argument(name, type=Path)
    citations.add_argument("--original-bib", type=Path)
    citations.add_argument("--original-paper", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "metrics":
            result = summarize(args.root, args.ledgers)
        else:
            result = check_citations(
                args.paper, args.bib, args.report, args.original_bib, args.original_paper
            )
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except (OSError, ValueError, TypeError, AttributeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
