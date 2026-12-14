"""FE-F10-16 research-only invariants."""
import unittest

import numpy as np

from active_gap import first
from online import Spatial, estimate, observation
from rpm import spectrum
from vad_trace import audit


class DiagnosticsTest(unittest.TestCase):
    def test_mean_only_in_mid_band(self):
        history = np.zeros((3, 161))
        history[2, :] = 6.
        actual = estimate(history, "mean")
        self.assertTrue(np.all(actual[20:68] == 2))
        self.assertFalse(actual[:20].any() or actual[68:].any())
        self.assertFalse(estimate(history, "subtract").any())

    def test_mean_reset(self):
        state = Spatial(np.zeros(161), "mean")
        for _ in range(103):
            state.process(np.ones((160, 2)), True)
        self.assertEqual(len(state.history), 101)
        state.process(np.zeros((160, 2)), False)
        self.assertFalse(state.history)
        # A disabled STFT still has roundoff from the preceding input hop.
        bypass = Spatial(np.zeros(161), "mean")
        bypass.process(np.ones((160, 2)), False)
        silence = np.zeros((160, 2))
        bypass.process(silence, False)
        np.testing.assert_array_equal(state.process(silence, False), bypass.process(silence, False))
        np.testing.assert_array_equal(state.process(silence, False), 0)

    def test_first_window(self):
        x = np.zeros((401, 480))
        self.assertIsNone(first(x))
        x[201:] = 1
        x[150:200] = 1
        self.assertEqual(first(x), 1)
        self.assertIsNone(first(x[:400]))
        x[200] = 1
        self.assertEqual(first(x), 0)

    def test_stereo_power(self):
        x = np.random.RandomState(16).normal(size=(640, 2))
        p = observation(x, spectrum, "subtract")
        d = observation(x, spectrum, "difference")
        avg = sum(abs(spectrum(v))**2 for v in x.T)/2
        np.testing.assert_allclose(p[:, 20:68], avg[:, 20:68], rtol=1e-12)
        np.testing.assert_array_equal(p[:, :20], d[:, :20])
        np.testing.assert_array_equal(p[:, 68:], d[:, 68:])

    def test_invalid_hop(self):
        s = Spatial(np.zeros(161), "band")
        for block in (np.zeros((159, 2)), np.full((160, 2), np.nan)):
            with self.assertRaises(ValueError):
                s.process(block, True)
        self.assertFalse(s.history)

    def test_audit(self):
        good = np.zeros((800, 9))
        good[:, [2, 7]] = .001
        audit(good)
        for column in (2, 4, 5, 6, 8):
            bad = good.copy()
            bad[33, column] = 1.
            with self.assertRaises(ValueError):
                audit(bad)


if __name__ == "__main__":
    unittest.main()
