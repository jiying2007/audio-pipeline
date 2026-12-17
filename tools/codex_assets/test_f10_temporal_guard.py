"""FE-517/518 decision boundaries and independent streams."""
import json
from pathlib import Path
import unittest

import numpy as np

from .f10_dual_window import dual
from .f10_learned_guard import against, detector
from .f10_temporal_guard import (BASE, MODEL, brief, consecutive, highpass_mix,
                                 positive, smooth_mix, verify)

FOLDER = Path(__file__).resolve().parents[2]/"docs/research/frontend-evolution-v1"


class TemporalTests(unittest.TestCase):
    def test_smooth_boundaries(self):
        wet = np.zeros(512, dtype=np.int16)
        dry = wet.copy()
        dry[255] = 1200
        result = smooth_mix(wet, dry)
        np.testing.assert_array_equal(result[254:257], [100, 300, 0])
        wet[1] = dry[1] = 32767
        wet[2], dry[2] = -32768, 32767
        self.assertEqual(smooth_mix(wet, dry)[1], 32767)
        np.testing.assert_array_equal(smooth_mix(wet, wet), wet)
        np.testing.assert_array_equal(highpass_mix(wet, wet), wet)

    def test_mix_prefix(self):
        model = json.loads((FOLDER/"FE_F10_512model.results.json").read_bytes())["model"]
        y = np.random.default_rng(528).integers(-250, 250, 256*85, dtype=np.int16)
        y[256*41:256*44] *= 8
        for options in (dict(recent=True), dict(mixer=highpass_mix), dict(mixer=smooth_mix),
                        dict(mixer=smooth_mix, confirm=True)):
            def run(x):
                return brief(x, np.zeros_like(x), model, blend=True, fade=True, **options)
            entire = run(y)
            for n in (1, 32, 33, 34, 41, 42, 45, 76, 84):
                x = y[:n*256]
                np.testing.assert_array_equal(run(x), entire[:len(x)])

    def test_background_alignment(self):
        from .f10_background_attribution import analyse
        rows = analyse(FOLDER)
        self.assertEqual([row["weak_hops"] for row in rows], [[70, 77, 84, 113], [95]])
        for row in rows:
            self.assertAlmostEqual(sum(row["ordered_share"]), 1.)

    def test_sequence(self):
        decide = consecutive()
        scores = [1, 0, 1, 1, -1, 2, 1]
        self.assertEqual([decide(s, 1) for s in scores],
                         [False, False, False, True, False, True, True])
        self.assertFalse(consecutive()(1, 1))
        self.assertTrue(positive(1, 1))
        self.assertFalse(positive(0, 1))

    def test_pair_sum(self):
        decide = consecutive(True)
        self.assertEqual([decide(s, 1) for s in (0.5, 0.5, 0.6, 0, 1, 2, 0.1)],
                         [False, False, True, False, False, True, True])

    def test_pair(self):
        rows = json.loads((FOLDER/"FE_F10_512.results.json").read_bytes())["rows"]
        for changed in (rows[:-1], rows[::-1]):
            with self.assertRaises(ValueError):
                against(dict(rows=changed), FOLDER, "512", BASE)

    def test_prefix(self):
        path = FOLDER/"FE_F10_512model.results.json"
        verify(path, MODEL)
        model = json.loads(path.read_bytes())["model"]
        y = np.random.default_rng(517).integers(-250, 250, 256*80, dtype=np.int16)
        y[256*43:256*47] *= 8
        # Force a weak score on every eligible hop, including the final one.
        weak = dict(model, v=[0.]*12, c=0.5, threshold=1.)
        out = brief(y, np.zeros_like(y), weak)
        np.testing.assert_array_equal(out[33*256:], y[32*256:-256])
        for hops in (32, 33, 34, 35, 79):
            x = y[:hops*256]
            np.testing.assert_array_equal(brief(x, np.zeros_like(x), weak), out[:len(x)])
        for fade in (False, True):
            result = brief(y, np.zeros_like(y), model, blend=True, fade=fade)
            for hops in (33, 34, 44, 46, 79):
                x = y[:hops*256]
                prefix = brief(x, np.zeros_like(x), model, blend=True, fade=fade)
                np.testing.assert_array_equal(prefix, result[:len(x)])

        def run(x, decision):
            return dual(x, np.zeros_like(x), immediate=True,
                        trigger=detector(model, decision=decision))

        for factory in (consecutive, lambda: positive, lambda: consecutive(True)):
            entire = run(y, factory())
            for hops in (32, 33, 34, 43, 44, 45, 48, 79):
                x = y[:hops*256]
                np.testing.assert_array_equal(run(x, factory()), entire[:len(x)])
