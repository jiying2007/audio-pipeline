"""Reject inconsistent records without touching the working tree."""

import json
import unittest

if __package__:
    from .check_registry import REGISTRY, checked, verify
else:
    from check_registry import REGISTRY, checked, verify


class RegistryTests(unittest.TestCase):
    def test_outside(self):
        for path in ("../README.md", str(REGISTRY), "research/../README.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                checked(path)

    def test_invalid_study(self):
        for field, value in (("profile", "invalid"), ("status", "released"),
                             ("documents", []), ("evidence", [])):
            data = json.loads(REGISTRY.read_text())
            data["studies"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(data)

    def test_records(self):
        for fault in ("duplicate", "orphan", "digest", "model", "study"):
            data = json.loads(REGISTRY.read_text())
            study = data["studies"][0]
            if fault == "duplicate":
                study["documents"].append(study["documents"][0])
            elif fault == "orphan":
                study["documents"].pop()
            elif fault == "digest":
                study["evidence"][0]["sha256"] = "0" * 64
            elif fault == "model":
                data["model"]["source"] = "README.md"
            else:
                data["studies"].append(study)
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                verify(data)


if __name__ == "__main__":
    unittest.main()
