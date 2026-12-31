#!/usr/bin/env python3
"""The generated project manifest must preserve the complete scoped inventory."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FULL_OBJECT_ID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


class ProjectManifestTests(unittest.TestCase):
    def test_projects_json_matches_account_metrics_and_org_anchor(self):
        manifest = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
        metrics = json.loads((ROOT / "metrics.json").read_text(encoding="utf-8"))
        projects = manifest["projects"]

        self.assertEqual(manifest["schema"], 3)
        self.assertEqual(manifest["owner"], metrics["owner"])
        identities = [entry["repository"].casefold() for entry in projects]
        self.assertEqual(len(identities), len(set(identities)), "duplicate repository identities")

        by_repository = {entry["repository"].casefold(): entry for entry in projects}
        account_repositories = {
            f'{manifest["owner"]}/{entry["name"]}'.casefold()
            for entry in metrics["repos"]
        }
        self.assertTrue(
            account_repositories.issubset(by_repository),
            "projects.json must include every account repository; "
            f"missing={sorted(account_repositories - set(by_repository))}",
        )

        for entry in projects:
            repository = entry["repository"]
            self.assertRegex(repository, r"^[^/]+/[^/]+$")
            self.assertEqual(entry["id"], repository.casefold())
            self.assertRegex(entry["ref"], FULL_OBJECT_ID)
            self.assertTrue(entry["default_branch"])
            self.assertEqual(entry["status"], "ARCHIVED" if entry["archived"] else "ACTIVE")

        genesis = by_repository.get("genesis-engine-project/genesis")
        self.assertIsNotNone(genesis, "canonical organization-owned GENESIS must be present")
        self.assertEqual(genesis["default_branch"], "main")
        self.assertRegex(genesis["ref"], FULL_OBJECT_ID)
        self.assertEqual(genesis["ref"], "d99910d3d1e2d6e14ee70ac3bc9399d13b643489df697bfa212d5daf04bfe7b4")


if __name__ == "__main__":
    unittest.main(verbosity=2)
