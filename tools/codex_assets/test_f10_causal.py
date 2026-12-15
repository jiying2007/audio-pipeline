"""Checks for the research-only causal fit and protected output."""
import unittest
from pathlib import Path

import numpy as np

from .f10_causal_fit import fit, MAX_LAG
from .f10_band_guard import band_guard
from .f10_dense_replay import diffuse
from .f10_joined import delayed, front, transitions
from .f10_onset_eval import failures, verify
from .f10_stationary import limit


class CausalTests(unittest.TestCase):
    def test_sparse_positions(self):
        x = np.random.default_rng(75).normal(size=10240)
        y = np.column_stack((np.roll(x, 1), np.roll(x, MAX_LAG)))
        h = fit(x, y, True, 24)
        np.testing.assert_array_equal(np.argmax(abs(h), axis=0), [1, MAX_LAG])
        self.assertLess(np.linalg.norm(h-np.eye(MAX_LAG+1)[:, [1, MAX_LAG]]), 0.01)
        np.testing.assert_array_equal(fit(x*0, y, True, 24), np.zeros_like(h))

    def test_echo_prefix(self):
        _, x, r, _ = next(diffuse(490))
        n = 256*79
        out = delayed(front(x[:2*n], r[:2*n]), r[:2*n])
        np.testing.assert_array_equal(delayed(front(x[:n], r[:n]), r[:n]), out[:n])

    def test_pending_prefix_and_delay(self):
        x, r, _ = transitions(498)
        y = front(x, r)
        result = delayed(y, r)
        np.testing.assert_array_equal(result[:256], 0)
        for k in (1, 32, 33, 124, 125, 126, 127, 312, 313, 314):
            n = k*256
            np.testing.assert_array_equal(delayed(y[:n], r[:n]), result[:n])
        np.testing.assert_array_equal(result, delayed(y, r))

    def test_zero_ref_and_activity(self):
        x = np.random.default_rng(78).integers(-1000, 1000, size=256*128, dtype=np.int16)
        r = np.ones_like(x)
        np.testing.assert_array_equal(delayed(x, r)[256:], x[:-256])
        np.testing.assert_array_equal(limit(x*0, r*0, True), x*0)

    def test_band_lookahead(self):
        x, r, _ = transitions(499)
        y = front(x, r)
        for hops, short, confirm in ((1, False, False), (2, False, False),
                                     (1, True, False), (1, True, True)):
            result = band_guard(y, r, hops, short, confirm)
            np.testing.assert_array_equal(result[:256*hops], 0)
            for k in (31, 34, 125, 126, 311, 313, 314):
                n = k*256
                np.testing.assert_array_equal(band_guard(y[:n], r[:n], hops, short, confirm),
                                              result[:n])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            delayed(np.zeros(257), np.zeros(257))
        with self.assertRaises(ValueError):
            band_guard(np.zeros(256), np.zeros(255))
        with self.assertRaises(ValueError):
            front(np.zeros((256, 1)), np.zeros(256))
        with self.assertRaises(ValueError):
            fit(np.zeros(MAX_LAG), np.zeros((MAX_LAG, 2)))
        with self.assertRaises(ValueError):
            verify(Path(__file__), "0"*64)

    def test_reversed_onset(self):
        old = dict(noise=0, clips=0, gain=1, onset=1, sisdr=10)
        self.assertEqual(failures(old, dict(old, noise=-4, onset=-1)), ["onset"])
        self.assertEqual(failures(old, dict(old, noise=-4, gain=0)), ["gain"])
