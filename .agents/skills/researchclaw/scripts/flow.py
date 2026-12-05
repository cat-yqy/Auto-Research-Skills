"""Maintain a local run of the 23-stage ResearchClaw Codex workflow."""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from checks import check_stage
from evidence import read_json
from stages import GATE_RETURNS, REVIEW_MODES, STAGES, outputs


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def inventory(folder):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError(f"Missing or linked artifact directory: {folder}")
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Store the file or a data manifest in place of this symlink: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f"Expected a regular artifact file: {path}")
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
        files[path.relative_to(folder).as_posix()] = h.hexdigest()
    return files


def digest(folder):
    return hashlib.sha256(dump(inventory(folder)).encode()).hexdigest()


@contextmanager
def locked(root, create=False):
    if create:
        root.mkdir(parents=True, exist_ok=True)
    elif not (root / "checkpoint.json").is_file():
        raise ValueError(f"No checkpoint at {root}")
    with (root / ".flow.lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def save(root, state):
    fd, name = tempfile.mkstemp(dir=root, prefix=".checkpoint-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(dump(state))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, root / "checkpoint.json")
    finally:
        Path(name).unlink(missing_ok=True)


def directory(root, number, version):
    return root / f"stage-{number:02d}" / f"v{version}"


def active_dir(root, state):
    return directory(root, state["stage"], state["versions"][str(state["stage"])])


def token(state):
    attempt = f"{state['stage']:02d}.{state['versions'][str(state['stage'])]}"
    if state["status"] == "review":
        return f"{attempt}@{state['review_digest'][:16]}"
    return attempt


def log(state, action, reason="", **details):
    state["history"].append(
        {
            "at": token(state),
            "action": action,
            "time": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            **details,
        }
    )


def activate(root, state, number):
    key = str(number)
    version = state["versions"].get(key, 0) + 1
    directory(root, number, version).mkdir(parents=True, exist_ok=True)
    state["versions"][key] = version
    state.update(stage=number, status="working")
    state.pop("review_digest", None)


def initialize(root, args):
    if any(p.name != ".flow.lock" for p in root.iterdir()):
        raise ValueError("Choose a new or empty run directory. Use status for an existing run.")
    if not args.topic.strip() or not 1 <= args.quality_threshold <= 10:
        raise ValueError("Provide a topic and a quality threshold in [1, 10]")
    if args.study == "documentary" and args.engine == "atomic":
        raise ValueError("Atomic execution applies to empirical experiments")
    if (args.mode == "custom") != (args.review_at is not None):
        raise ValueError("Supply --review-at with --mode custom")
    reviews = set(REVIEW_MODES[args.mode])
    if args.review_at is not None:
        reviews = {int(n) for n in args.review_at.split(",")}
        if not reviews <= STAGES.keys():
            raise ValueError("Review stages must be in [1, 23]")
    if args.profile == "hep_ph":
        reviews.add(10)
    state = {
        "schema": 1,
        "topic": args.topic,
        "mode": args.mode,
        "review_at": sorted(reviews),
        "study": args.study,
        "profile": args.profile,
        "engine": args.engine,
        "quality_threshold": args.quality_threshold,
        "decision_loops": 0,
        "versions": {},
        "accepted": {},
        "history": [],
    }
    activate(root, state, 1)
    log(state, "init")
    return state


def inputs_for(root, state, number):
    return {n: directory(root, n, state["accepted"][str(n)]["version"]) for n in STAGES[number].inputs}


def status(root, state):
    number = state["stage"]
    stage = STAGES[number]
    result = {
        k: state[k]
        for k in (
            "topic",
            "mode",
            "review_at",
            "study",
            "profile",
            "engine",
            "quality_threshold",
            "decision_loops",
            "status",
            "stage",
        )
    }
    result.update(
        at=token(state),
        name=stage.name,
        phase=stage.phase,
        skill=f"researchclaw-{stage.skill}",
        output_dir=str(active_dir(root, state)),
        outputs=outputs(number, state),
        inputs={n: str(path) for n, path in inputs_for(root, state, number).items()},
        last_event=state["history"][-1],
    )
    if state["status"] == "complete":
        result["bundle_dir"] = str(bundle_dir(root, state))
    return result


def verify(root, state, numbers=None):
    keys = state["accepted"] if numbers is None else map(str, numbers)
    for key in keys:
        accepted = state["accepted"][key]
        path = directory(root, int(key), accepted["version"])
        if digest(path) != accepted["sha256"]:
            raise ValueError(
                f"Accepted content has changed at {path}. Restore it or reopen from stage {key}."
            )
    if state["status"] == "review" and digest(active_dir(root, state)) != state["review_digest"]:
        raise ValueError(
            "Review copy has changed. Run finish again and review the refreshed artifacts."
        )


def rollback(root, state, target):
    state["accepted"] = {k: v for k, v in state["accepted"].items() if int(k) < target}
    activate(root, state, target)


def accept(root, state, fingerprint, decision):
    number = state["stage"]
    if number == 15 and decision in ("PIVOT", "REFINE"):
        if state["decision_loops"] >= 2:
            state["status"] = "blocked"
            log(
                state,
                "loop_limit",
                "Two decision rollbacks used. Reassess the scope and available evidence.",
                decision=decision,
            )
            return
        target = 8 if decision == "PIVOT" else (12 if state["engine"] == "atomic" else 13)
        state["decision_loops"] += 1
        log(state, "decision", decision=decision, target=target, sha256=fingerprint)
        rollback(root, state, target)
        return
    state["accepted"][str(number)] = {"version": state["versions"][str(number)], "sha256": fingerprint}
    log(state, "accepted", decision=decision, sha256=fingerprint)
    state.pop("review_digest", None)
    if number == 23:
        state["status"] = "complete"
    else:
        activate(root, state, number + 1)


def change(root, state, args):
    number, current, action = state["stage"], state["status"], args.command
    if args.at != token(state):
        raise ValueError(f"Stale attempt {args.at}. Read status; current attempt is {token(state)}.")
    if hasattr(args, "reason") and not args.reason.strip():
        raise ValueError("Record a nonempty reason")
    if action == "reopen":
        if not 1 <= args.from_stage <= number:
            raise ValueError("Can only reopen an existing stage")
        log(state, "reopened", args.reason, target=args.from_stage)
        rollback(root, state, args.from_stage)
        return
    if action == "reject":
        targets = dict(GATE_RETURNS)
        if state["profile"] == "hep_ph":
            targets[10] = 9
        if current != "review" and not (current == "working" and number in targets):
            raise ValueError("Reject an active gate or a stage awaiting review")
        target = targets.get(number, number)
        log(state, "rejected", args.reason, target=target)
        rollback(root, state, target)
        return
    if action == "block" and current == "working":
        state["status"] = "blocked"
        log(state, "blocked", args.reason)
        return
    if action == "resume" and current == "blocked":
        verify(root, state)
        state["status"] = "working"
        log(state, "resumed", args.reason)
        return
    if action == "approve" and current != "review":
        raise ValueError("Approval requires a stage awaiting review")
    if action not in ("approve", "finish") or current not in ("working", "review"):
        raise ValueError(f"Cannot {action} while {current}")
    folder = active_dir(root, state)
    # A draft may be refreshed with finish, but an approval binds to the reviewed digest.
    verifying = state if action == "approve" else {**state, "status": "working"}
    verify(root, verifying, STAGES[number].inputs)
    fingerprint = digest(folder)
    decision = check_stage(root, state, number, folder, inputs_for(root, state, number))
    if action == "finish" and number in state["review_at"]:
        state.update(status="review", review_digest=fingerprint)
        log(state, "review_requested", sha256=fingerprint)
        return
    if action == "approve":
        log(state, "approved", args.reason, sha256=fingerprint)
    accept(root, state, fingerprint, decision)


def bundle_dir(root, state):
    return root / "deliverables" / f"v{state['versions']['23']}"


def bundle(root, state):
    if state["status"] != "complete":
        raise ValueError("Local packaging requires the completed citation check at stage 23")
    verify(root, state)
    dest = bundle_dir(root, state)
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        package = Path(tmp) / "bundle"
        package.mkdir()

        def copy(number, source, name=None):
            path = directory(root, number, state["accepted"][str(number)]["version"]) / source
            target = package / (name or source)
            if path.is_dir():
                shutil.copytree(path, target)
            else:
                shutil.copy2(path, target)

        copy(23, "paper_final_verified.md", "paper_final.md")
        copy(23, "references_verified.bib", "references.bib")
        copy(23, "verification_report.json")
        for name in ("figures", "typeset"):
            if (active_dir(root, state) / name).is_dir():
                copy(23, name)
        copy(22, "code" if state["study"] == "empirical" else "materials")
        copy(21, "archive.md")
        copy(21, "bundle_index.json")
        copy(20, "quality_report.json")
        copy(19, "claims.jsonl")
        copy(14, "experiment_summary.json" if state["study"] == "empirical" else "evidence_map.json")
        (package / "manifest.json").write_text(dump(inventory(package)), encoding="utf-8")
        if dest.exists():
            if inventory(dest) != inventory(package):
                raise ValueError(
                    f"Existing bundle differs: {dest}. Preserve existing edits before repackaging."
                )
        else:
            package.rename(dest)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Start a run in a new or empty directory")
    init.add_argument("--topic", required=True)
    init.add_argument("--study", choices=("empirical", "documentary"), default="empirical")
    init.add_argument("--profile", default="general")
    init.add_argument("--engine", choices=("standard", "atomic"), default="standard")
    init.add_argument("--mode", choices=REVIEW_MODES, default="gate-only")
    init.add_argument("--review-at", help="Comma-separated stage numbers for custom mode")
    init.add_argument("--quality-threshold", type=float, default=4.0)
    init.add_argument("run", type=Path)
    for action, help_text in (
        ("status", "Show the active attempt, inputs and required outputs"),
        ("history", "Print the decision and revision history"),
        ("verify", "Recompute accepted artifact hashes"),
        ("finish", "Validate current work and advance or request review"),
        ("approve", "Record a received human approval for the reviewed files"),
        ("reject", "Return a gate or review for rework"),
        ("reopen", "Invalidate downstream handoffs and create a fresh attempt"),
        ("block", "Record a missing input, execution failure or evidence deficit"),
        ("resume", "Resume blocked work after its cause has been addressed"),
        ("bundle", "Package the verified deliverables locally"),
    ):
        sub = commands.add_parser(action, help=help_text)
        sub.add_argument("run", type=Path)
        if action in ("finish", "approve", "reject", "block", "resume", "reopen"):
            sub.add_argument("--at", required=True, help="Exact attempt token from status, e.g. 05.1")
        if action in ("approve", "reject", "block", "resume", "reopen"):
            sub.add_argument("--reason", required=True)
        if action == "reopen":
            sub.add_argument("--from-stage", type=int, required=True)
    args = parser.parse_args()
    root = args.run.resolve()
    try:
        with locked(root, create=args.command == "init"):
            if args.command == "init":
                state = initialize(root, args)
                save(root, state)
            else:
                state = read_json(root / "checkpoint.json")
                if state.get("schema") != 1:
                    raise ValueError("Unrecognized checkpoint schema")
                if args.command == "history":
                    print(dump(state["history"]), end="")
                    return
                if args.command == "verify":
                    verify(root, state)
                    print(f"Verified {len(state['accepted'])} accepted stages.")
                    return
                if args.command == "bundle":
                    print(bundle(root, state))
                    return
                if args.command != "status":
                    change(root, state, args)
                    save(root, state)
            print(dump(status(root, state)), end="")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"flow: {error}")


if __name__ == "__main__":
    main()
