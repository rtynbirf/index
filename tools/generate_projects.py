#!/usr/bin/env python3
"""Generate the canonical projects.json projection from inv-automat evidence.

The input is the existing inv-automat docs/inventory.json artifact. This module
does not discover repositories itself: inv-automat remains the inventory
collector, while index owns the canonical project-manifest projection.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SHA_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
REQUIRED_SCOPE_STATUS = "DISCOVERED_SCOPE_COMPLETE"


def build_manifest(snapshot: dict) -> dict:
    status = snapshot.get("portfolio_inventory_status")
    if status != REQUIRED_SCOPE_STATUS:
        raise ValueError(f"portfolio inventory is not complete for its declared scope: {status!r}")
    rows = snapshot.get("portfolio_inventory")
    if not isinstance(rows, list) or not rows:
        raise ValueError("portfolio_inventory is missing or empty")

    projects = []
    seen = set()
    for row in rows:
        repository = row.get("repository")
        if not isinstance(repository, str) or repository.count("/") != 1:
            raise ValueError(f"invalid repository identity: {repository!r}")
        key = repository.casefold()
        if key in seen:
            raise ValueError(f"duplicate repository identity: {repository}")
        seen.add(key)

        if row.get("head_status") != "RESOLVED":
            raise ValueError(f"default-branch HEAD is unresolved: {repository}")
        sha = row.get("head_sha")
        if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
            raise ValueError(f"invalid full Git commit SHA for {repository}: {sha!r}")
        branch = row.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise ValueError(f"default branch is missing: {repository}")

        projects.append({
            "id": repository.casefold(),
            "repository": repository,
            "ref": sha,
            "status": "ARCHIVED" if row.get("archived") else "ACTIVE",
            "visibility": row.get("visibility", "UNKNOWN"),
            "archived": bool(row.get("archived", False)),
            "fork": bool(row.get("fork", False)),
            "default_branch": branch,
            "size_kb": row.get("size_kb"),
            "description": row.get("description") or "",
            "pushed_at": row.get("pushed_at"),
        })

    projects.sort(key=lambda item: item["repository"].casefold())
    profile = snapshot.get("profile") or {}
    meta = snapshot.get("meta") or {}
    return {
        "schema": 3,
        "owner": profile.get("login") or meta.get("user"),
        "generated": meta.get("run_finished"),
        "source": {
            "repository": "rtynbirf/inv-automat",
            "path": "docs/inventory.json",
            "run_id": meta.get("run_started"),
            "scope": snapshot.get("portfolio_inventory_scope"),
            "status": status,
        },
        "projects": projects,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true",
                        help="fail if output differs; do not write")
    args = parser.parse_args(argv)
    try:
        snapshot = json.loads(args.input.read_text(encoding="utf-8"))
        manifest = build_manifest(snapshot)
        rendered = json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"
        if args.check:
            if not args.output or not args.output.exists():
                raise ValueError("--check requires an existing --output file")
            current = args.output.read_text(encoding="utf-8")
            if current != rendered:
                raise ValueError("projects.json differs from generated inventory projection")
        elif args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            sys.stdout.write(rendered)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"projects generator: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
