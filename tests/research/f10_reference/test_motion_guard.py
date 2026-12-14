"""Tests for the ONLINE-24 development harness."""
import unittest

import numpy as np

from motion_corr import MID, coherence
from motion_guard import Guard, Half, check


class TestGuard(unittest.TestCase):
    def test_delay_and_scaling(self):
        rng = np.random.RandomState(240)
        x = rng.randn(320)
        for lag in range(-2, 3):
            pair = np.column_stack((x, np.roll(x, lag)))
            self.assertGreater(coherence(pair), .99)
            self.assertAlmostEqual(coherence(pair), coherence(pair*.25))
        self.assertEqual(coherence(np.zeros_like(pair)), 0)

    def test_both_arms(self):
        for cls in (Guard, Half):
            check(cls)

    def test_invalid_hop_does_not_clear_state(self):
        for cls in (Guard, Half):
            state = cls(np.zeros(161))
            x = np.random.RandomState(42).randn(160, 1)
            state.process(np.repeat(x, 2, axis=1), True)
            previous = tuple(state.corr)
            with self.assertRaises(ValueError):
                state.process(np.full((160, 2), np.inf), False)
            self.assertEqual(tuple(state.corr), previous)
            self.assertFalse(state.band[MID].any())
            self.assertTrue(state.band[68:150].all())

    def test_one_silent_microphone(self):
        x = np.random.RandomState(24).randn(320)
        self.assertEqual(coherence(np.column_stack((x, np.zeros_like(x)))), 0)


if __name__ == "__main__":
    unittest.main()
