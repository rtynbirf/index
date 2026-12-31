#!/usr/bin/env python3
"""The curated project manifest must cover every active account repository."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProjectManifestTests(unittest.TestCase):
    def test_projects_json_matches_active_metrics_inventory(self):
        projects = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
        metrics = json.loads((ROOT / "metrics.json").read_text(encoding="utf-8"))
        manifest_ids = [entry["id"] for entry in projects["projects"]]
        active_names = sorted(
            entry["name"] for entry in metrics["repos"] if not entry.get("archived", False)
        )
        self.assertEqual(len(manifest_ids), len(set(manifest_ids)), "duplicate project IDs")
        self.assertEqual(
            sorted(manifest_ids),
            active_names,
            "projects.json must include every active account repo; "
            f"missing={sorted(set(active_names) - set(manifest_ids))}, "
            f"extra={sorted(set(manifest_ids) - set(active_names))}",
        )
        for entry in projects["projects"]:
            self.assertEqual(entry["status"], "ACTIVE")
            self.assertRegex(entry["ref"], r"^[0-9a-f]{12}$")
            self.assertEqual(entry["repository"], f'{projects["owner"]}/{entry["id"]}')


if __name__ == "__main__":
    unittest.main(verbosity=2)
