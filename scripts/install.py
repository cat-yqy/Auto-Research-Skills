"""Link the six skills into a project or a user's Codex skill directory."""

import argparse
import sys
from pathlib import Path


def install(destination):
    source = Path(__file__).resolve().parents[1] / ".agents" / "skills"
    skills = sorted(p.parent for p in source.glob("researchclaw*/SKILL.md"))
    if not skills:
        raise ValueError(f"No ResearchClaw skills found in {source}")
    destination.mkdir(parents=True, exist_ok=True)
    pending = []
    for skill in skills:
        target = destination / skill.name
        if target.resolve() == skill:
            continue
        if target.is_symlink() or target.exists():
            raise ValueError(
                f"Name already in use: {target}. Choose another scope or resolve the conflict."
            )
        pending.append((target, skill))
    for target, skill in pending:
        try:
            target.symlink_to(skill, target_is_directory=True)
        except FileExistsError:
            if target.resolve() != skill:
                raise
    print(f"{len(skills)} skills available in {destination} ({len(pending)} new links).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--project", type=Path, help="Existing project root")
    group.add_argument("--user", action="store_true", help="Use ~/.agents/skills")
    group.add_argument("--dest", type=Path, help="Exact discovery directory for a custom Codex setup")
    args = parser.parse_args()
    if args.project is not None and not args.project.is_dir():
        parser.error("--project must name an existing project directory")
    if args.project is not None:
        destination = args.project / ".agents" / "skills"
    elif args.user:
        destination = Path.home() / ".agents" / "skills"
    else:
        destination = args.dest
    try:
        install(destination.expanduser().resolve())
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f"install: {error}")
