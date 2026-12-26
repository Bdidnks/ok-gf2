#!/usr/bin/env python3
"""
Personal fork four-segment version release script (vMAJOR.MINOR.PATCH.REV).

Policy:
- Base version is the maximum 3-segment (MAJOR.MINOR.PATCH) version across
  upstream (AliceJump/ok-gf2, read-only) and local fork tags.
- On the same base, increment the 4th segment (REV).
- On a new base (no vMAJOR.MINOR.PATCH.REV tags yet), start at .1.
- Never emit or push a 3-segment tag.

Usage:
    python scripts/release/auto_release.py --next-only   # Print next vX.Y.Z.R tag
    python scripts/release/auto_release.py --dry-run     # Show planned actions only
    python scripts/release/auto_release.py               # Interactive create & push tag
"""

import re
import subprocess
import sys

UPSTREAM_URL = "https://github.com/AliceJump/ok-gf2.git"
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?$", re.IGNORECASE)
FORK_TAG_RE = re.compile(r"^v\d+\.\d+\.\d+\.\d+$")


def parse_version_tag(tag: str) -> tuple[tuple[int, int, int], int | None] | None:
    """Return ((major, minor, patch), rev_or_none) if tag matches vX.Y.Z or vX.Y.Z.R."""
    match = TAG_RE.match(tag.strip())
    if not match:
        return None
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    rev = int(match.group(4)) if match.group(4) is not None else None
    return (major, minor, patch), rev


def get_local_tags() -> list[str]:
    result = subprocess.run(["git", "tag", "-l"], capture_output=True, text=True, check=True)
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def get_upstream_tags(url: str = UPSTREAM_URL) -> list[str]:
    """Read upstream tags without modifying any remote or local refs."""
    try:
        result = subprocess.run(
            ["git", "ls-remote", "--tags", "--refs", url],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
    except Exception:
        return []
    tags: list[str] = []
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[1].startswith("refs/tags/"):
            tags.append(parts[1][len("refs/tags/") :])
    return tags


def compute_next_fork_version(local_tags: list[str], upstream_tags: list[str] | None = None) -> str:
    """Compute next 4-segment tag vMAJOR.MINOR.PATCH.REV."""
    upstream_tags = upstream_tags or []

    bases: list[tuple[int, int, int]] = []
    revs_by_base: dict[tuple[int, int, int], list[int]] = {}

    for tag in upstream_tags:
        parsed = parse_version_tag(tag)
        if parsed is None:
            continue
        base, rev = parsed
        if rev is None:
            bases.append(base)

    for tag in local_tags:
        parsed = parse_version_tag(tag)
        if parsed is None:
            continue
        base, rev = parsed
        bases.append(base)
        if rev is not None:
            revs_by_base.setdefault(base, []).append(rev)

    if not bases:
        return "v0.0.1.1"

    max_base = max(bases)
    existing_revs = revs_by_base.get(max_base, [])
    next_rev = (max(existing_revs) + 1) if existing_revs else 1
    next_tag = f"v{max_base[0]}.{max_base[1]}.{max_base[2]}.{next_rev}"

    if not FORK_TAG_RE.match(next_tag):
        raise ValueError(f"Generated invalid fork tag: {next_tag}")
    return next_tag


def tag_exists_locally(tag: str) -> bool:
    result = subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], capture_output=True)
    return result.returncode == 0


def main() -> int:
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0

    next_only = "--next-only" in sys.argv
    dry_run = "--dry-run" in sys.argv or "-d" in sys.argv
    no_upstream = "--no-upstream" in sys.argv

    local_tags = get_local_tags()
    upstream_tags = [] if no_upstream else get_upstream_tags()
    next_tag = compute_next_fork_version(local_tags, upstream_tags)

    if next_only:
        print(next_tag)
        return 0

    print("=" * 60)
    print("Personal fork 4-segment release tool")
    print("=" * 60)
    print(f"Local tags count: {len(local_tags)}")
    print(f"Upstream tags fetched: {len(upstream_tags)}")
    print(f"Next version: {next_tag}")

    if dry_run:
        print("Dry-run mode:")
        print(f"  git tag -a {next_tag} -m <commit-message>")
        print(f"  git push origin {next_tag}")
        return 0

    if tag_exists_locally(next_tag):
        print(f"Tag already exists locally: {next_tag}", file=sys.stderr)
        return 1

    status = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=True)
    if status.stdout.strip():
        print("Working tree has uncommitted changes:")
        print(status.stdout)
        if input("Continue? (y/N): ").strip().lower() != "y":
            return 1

    if input(f"Create and push tag {next_tag}? (Y/n): ").strip().lower() == "n":
        return 1

    subprocess.run(["git", "push"], check=True)
    msg = subprocess.run(["git", "log", "-1", "--pretty=%B"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "tag", "-a", next_tag, "-m", msg or next_tag], check=True)
    subprocess.run(["git", "push", "origin", next_tag], check=True)
    print(f"Released {next_tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
