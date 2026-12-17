"""Spatial mix alignment and prefix checks."""
from pathlib import Path
import unittest

import numpy as np

from .f10_spatial_mix import MODEL, locked, periodic, process, weights
from .f10_spatial_probe import ratios
from .f10_temporal_guard import brief, smooth_mix

FOLDER = Path(__file__).resolve().parents[2]/"docs/research/frontend-evolution-v1"


class SpatialTests(unittest.TestCase):
    def test_periodic_history(self):
        t = np.arange(256*75)
        y = np.rint(2000*np.cos(2*np.pi*t/32)).astype(np.int16)
        pair = np.column_stack((y, y))
        out = periodic(y, pair)
        np.testing.assert_array_equal(out[:34*256], y[:34*256])
        np.testing.assert_allclose(out[34*256:], y[34*256:]/2, atol=1)
        for hops in (34, 35, 36, 69):
            n = hops*256
            np.testing.assert_array_equal(periodic(y[:n], pair[:n]), out[:n])
        np.testing.assert_array_equal(periodic(y, np.zeros_like(pair)), y)
        predicted = periodic(y, pair, True)
        np.testing.assert_allclose(predicted[34*256:], y[34*256:]/2, atol=1)
        altered = y.copy()
        altered[46*256:] = 0
        np.testing.assert_array_equal(periodic(altered, pair, True)[:46*256],
                                      predicted[:46*256])
        # The estimate does not use the new observation in its own hop.
        np.testing.assert_allclose(periodic(altered, pair, True)[46*256:47*256],
                                   -y[46*256:47*256]/2, atol=1)
        guarded = periodic(altered, pair, guarded=True)
        np.testing.assert_array_equal(guarded[46*256:], 0)
        np.testing.assert_array_equal(guarded[:46*256], predicted[:46*256])

    def test_alignment(self):
        x = np.zeros((256*6, 2), np.int16)
        x[256:512:2] = [-32768, 32767]
        np.testing.assert_array_equal(weights(x), [0, 0, 1, 0, 0])
        self.assertTrue(np.isfinite(ratios(x)).all())
        self.assertEqual(len(weights(x[:256])), 0)
        with self.assertRaises(ValueError):
            process(x[:, 0], x[:, 1], x[:-1], {})

    def test_prefix_and_bypass(self):
        rand = np.random.default_rng(533)
        pair = rand.integers(-500, 500, (256*86, 2), dtype=np.int16)
        y = pair[:, 0].copy()
        ref = np.zeros_like(y)
        model = locked(FOLDER, "512model", MODEL)["model"]
        expected = brief(y, ref, model, blend=True, fade=True, mixer=smooth_mix)
        np.testing.assert_array_equal(process(y, ref, pair, model, True), expected)
        identical = np.column_stack((y, y))
        np.testing.assert_array_equal(process(y, ref, identical, model), expected)
        full = process(y, ref, pair, model)
        self.assertTrue(np.any(full != expected))
        for hops in (1, 2, 3, 32, 33, 34, 45, 75, 85):
            n = 256*hops
            np.testing.assert_array_equal(process(y[:n], ref[:n], pair[:n], model), full[:n])
