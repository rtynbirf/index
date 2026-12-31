#!/usr/bin/env python3
"""Contract tests for the projects.json generator."""
import unittest

from tools.generate_projects import build_manifest


def row(repository, sha, **overrides):
    data = {
        "repository": repository,
        "head_status": "RESOLVED",
        "head_sha": sha,
        "default_branch": "main",
        "visibility": "public",
        "archived": False,
        "fork": False,
        "size_kb": 10,
        "description": "test",
    }
    data.update(overrides)
    return data


def snapshot(rows, status="DISCOVERED_SCOPE_COMPLETE"):
    return {
        "portfolio_inventory_status": status,
        "portfolio_inventory_scope": "fixture",
        "portfolio_inventory": rows,
        "profile": {"login": "rtynbirf"},
        "meta": {"run_finished": "2026-12-31T18:00:00Z",
                 "run_started": "R-test"},
    }


class ProjectsGeneratorTests(unittest.TestCase):
    def test_generates_full_sha_and_owner_qualified_identity(self):
        manifest = build_manifest(snapshot([
            row("rtynbirf/alpha", "a" * 40),
            row("genesis-engine-project/genesis", "b" * 40),
        ]))
        self.assertEqual(len(manifest["projects"]), 2)
        genesis = next(p for p in manifest["projects"]
                       if p["repository"].endswith("/genesis"))
        self.assertEqual(genesis["id"], "genesis-engine-project/genesis")
        self.assertEqual(genesis["ref"], "b" * 40)

    def test_sha256_object_id_is_preserved(self):
        sha256 = "d" * 64
        manifest = build_manifest(snapshot([
            row("genesis-engine-project/genesis", sha256),
        ]))
        self.assertEqual(manifest["projects"][0]["ref"], sha256)

    def test_archived_state_is_preserved(self):
        manifest = build_manifest(snapshot([
            row("rtynbirf/archive", "c" * 40, archived=True),
        ]))
        self.assertEqual(manifest["projects"][0]["status"], "ARCHIVED")

    def test_incomplete_inventory_is_rejected(self):
        with self.assertRaises(ValueError):
            build_manifest(snapshot([row("rtynbirf/alpha", "a" * 40)],
                                    status="INCOMPLETE"))

    def test_unresolved_head_is_rejected(self):
        with self.assertRaises(ValueError):
            build_manifest(snapshot([
                row("rtynbirf/alpha", "a" * 40, head_status="EMPTY_OR_UNRESOLVED")
            ]))

    def test_short_or_invalid_sha_is_rejected(self):
        with self.assertRaises(ValueError):
            build_manifest(snapshot([row("rtynbirf/alpha", "a" * 12)]))

    def test_duplicate_identity_is_rejected_case_insensitively(self):
        with self.assertRaises(ValueError):
            build_manifest(snapshot([
                row("rtynbirf/alpha", "a" * 40),
                row("RTYNBIRF/ALPHA", "b" * 40),
            ]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
