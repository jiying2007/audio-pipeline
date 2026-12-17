#!/usr/bin/env python3
"""Offline contract tests for ADR-0001 research freeze guard."""

from pathlib import Path
import importlib.util
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "research_freeze_guard", ROOT / "scripts" / "research_freeze_guard.py"
)
GUARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)


class ResearchFreezeGuardTests(unittest.TestCase):
    def test_self_test_passes(self):
        self.assertEqual(GUARD.self_test(), 0)

    def test_last_allowed_f10_batch_passes(self):
        self.assertEqual(
            GUARD.frozen_paths(["docs/research/frontend-evolution-v1/FE_F10_538_RESULTS.zh-CN.md"]),
            [],
        )

    def test_first_frozen_f10_batch_rejected(self):
        for path in (
            "docs/research/frontend-evolution-v1/FE_F10_539_RESULTS.zh-CN.md",
            "docs/research/frontend-evolution-v1/FE_F10_539.results.json",
        ):
            with self.subTest(path=path):
                self.assertEqual(len(GUARD.frozen_paths([path])), 1)

    def test_last_allowed_chain_round_passes(self):
        self.assertEqual(
            GUARD.frozen_paths([
                "research/experiments/end_to_end/CHAIN125.zh-CN.md",
                "research/experiments/end_to_end/chain125.json",
            ]),
            [],
        )

    def test_first_frozen_chain_round_rejected(self):
        for path in (
            "research/experiments/end_to_end/CHAIN126.zh-CN.md",
            "research/experiments/end_to_end/chain126.json",
        ):
            with self.subTest(path=path):
                self.assertEqual(len(GUARD.frozen_paths([path])), 1)

    def test_product_and_research_source_paths_not_blocked(self):
        self.assertEqual(
            GUARD.frozen_paths([
                "src/enhance/ap_ns.c",
                "research/acoustic_lab/src/echo/echo.c",
                "research/acoustic_lab/tests/test_echo.c",
            ]),
            [],
        )

    def test_override_requires_label_or_env(self):
        self.assertTrue(GUARD.override_active({"FREEZE_OVERRIDE": "1"}, ""))
        self.assertTrue(GUARD.override_active({}, "foo,freeze-override"))
        self.assertFalse(GUARD.override_active({}, "foo,bar"))
        self.assertFalse(GUARD.override_active({}, ""))

    def test_main_rejects_frozen_path_and_accepts_override(self):
        code = GUARD.main(["--paths", "docs/research/frontend-evolution-v1/FE_F10_539_RESULTS.zh-CN.md"])
        self.assertEqual(code, 1)
        import os
        os.environ["FREEZE_OVERRIDE"] = "1"
        try:
            code = GUARD.main(["--paths", "docs/research/frontend-evolution-v1/FE_F10_539_RESULTS.zh-CN.md"])
            self.assertEqual(code, 0)
        finally:
            os.environ.pop("FREEZE_OVERRIDE", None)


if __name__ == "__main__":
    unittest.main()
