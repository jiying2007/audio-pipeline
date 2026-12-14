"""Negative controls for the R12 import and historical workflow projection."""
import unittest
from pathlib import Path

import f10_delivery_scope as scope
from f10_quality_view import prior_quality, INSERTIONS


class Scope(unittest.TestCase):
    def test_reject_unknown_incomplete_or_reverse(self):
        member = (Path(__file__).parent / "f10_delivery_scope.py").read_bytes()
        with self.assertRaises(ValueError):
            scope.inventory({scope.MEMBER: (member, member)})
        with self.assertRaises(ValueError):
            scope.inventory({scope.MEMBER: (None, member + member)})
        with self.assertRaises(ValueError):
            scope.inventory({"missing": (member, None)})
        with self.assertRaises(ValueError):
            scope.verify({scope.MEMBER: (None, member)}, Path.cwd())
        for side in (0, 1):
            pair = [b"old", b"new"]
            baseline = scope.inventory({"path": pair})
            pair[side] += b"x"
            self.assertNotEqual(baseline, scope.inventory({"path": pair}))

    def test_quality_inserts_are_exact(self):
        actual = (Path(__file__).resolve().parents[3] / ".github/workflows/quality.yml").read_bytes()
        self.assertNotEqual(prior_quality(actual), actual)
        for block in INSERTIONS:
            with self.assertRaises(AssertionError):
                prior_quality(actual.replace(block.encode(), b"", 1))
        with self.assertRaises(AssertionError):
            prior_quality(actual + b"\n")


if __name__ == "__main__":
    unittest.main()
