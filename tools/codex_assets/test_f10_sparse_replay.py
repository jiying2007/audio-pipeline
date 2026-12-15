"""Run with python3 -B -m unittest tools.codex_assets.test_f10_sparse_replay."""
import json
import unittest
from unittest.mock import patch

import numpy as np

from .f10_common_replay import cases, gate, measure, pcm
from .f10_sparse_replay import render, estimate
from .f10_recorded_compare import compare


class ReplayTests(unittest.TestCase):
    def test_prefix(self):
        _, mic, ref, _ = next(c for c in cases(484) if c[0] == "double")
        length = 256 * 43
        np.testing.assert_array_equal(render(mic[:length], ref[:length], 3),
                                      render(mic[:2*length], ref[:2*length], 3)[:length])

    def test_no_reference(self):
        self.assertEqual(estimate(np.ones((5120, 2)), np.zeros(6656)), [])
        _, mic, ref, _ = next(cases(485))
        np.testing.assert_array_equal(render(mic, ref, 3)[256:], mic[:-256, 0])

    def test_invalid(self):
        for value in (np.nan, np.inf, 40000):
            with self.assertRaises(ValueError):
                pcm(np.array([value]))
        _, mic, ref, target = next(cases(484))
        with self.assertRaises(ValueError):
            measure("clean", mic, ref, target, 0, None)
        with patch("tools.codex_assets.f10_sparse_replay.spectral", return_value=np.array([np.nan])):
            with self.assertRaises(ValueError):
                render(mic, ref, 3)

    def test_silence_cannot_win(self):
        old = {k: dict(clips=0, silent=False, corrected_db=0) for k in ("noise", "motor", "echo")}
        new = {k: dict(v, silent=True, corrected_db=99) for k, v in old.items()}
        self.assertEqual(len(gate({484: new}, {484: old})), 3)

    def test_attenuation_is_not_improvement(self):
        row = {"A": dict(level=-10., correlated=-15.),
               "spectral": dict(level=np.float64(-20), correlated=-25., clips=0)}
        result = json.loads(json.dumps(compare([row]*16)))
        self.assertTrue(all(not r["passed"] and r["noise"] == 0 for r in result))
