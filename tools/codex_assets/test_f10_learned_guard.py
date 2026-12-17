"""Synthetic-only tests for the FE-512 guard and its compiled coefficients."""
import json
from pathlib import Path
import re
import unittest

import numpy as np

from .f10_dual_window import dual
from .f10_joined import front, transitions
from .f10_learned_guard import descriptors, detector, SHAPES
from .f10_onset_eval import verify

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT/"docs/research/frontend-evolution-v1/FE_F10_512model.results.json"
LOCK = "9257485cc45d07521b77d30069c4b05b158524b5ab4644b321242704a26587d9"


class LearnedTests(unittest.TestCase):
    def setUp(self):
        verify(MODEL, LOCK)
        self.model = json.loads(MODEL.read_bytes())["model"]

    def test_coefficients(self):
        source = (ROOT/"tests/research/f10_reference/learned_weights.h").read_text()
        count = 0
        for key in SHAPES:
            values = source.split("fe512_"+key, 1)[1].split(";", 1)[0]
            found = re.findall(r"(-?\d+\.\d+e[-+]\d+)f", values)
            count += len(found)
            np.testing.assert_array_equal(np.array(found, np.float32),
                                          np.asarray(self.model[key], np.float32).ravel())
        self.assertEqual(count, 390)

    def test_dimensions(self):
        for key, value in (("threshold", np.nan), ("scale", [0]*26), ("b", [])):
            with self.assertRaises(ValueError):
                detector(dict(self.model, **{key: value}))
        with self.assertRaises(ValueError):
            descriptors(np.ones(256), np.ones(256))
        with self.assertRaises(ValueError):
            verify(MODEL, "0"*64)

    def test_feature_parity(self):
        rng = np.random.default_rng(514)
        powers = rng.random((4, 257))
        batch = descriptors(powers, powers*0.5)
        for p, x in zip(powers, batch):
            np.testing.assert_allclose(descriptors(p, p*0.5), x)
        np.testing.assert_array_equal(descriptors(np.zeros(257), np.zeros(257)), 0.)

    def test_prefix(self):
        mic, ref, _ = transitions(498)
        y = front(mic, ref)
        trigger = detector(self.model)
        entire = dual(y, ref, immediate=True, trigger=trigger)
        for hops in (1, 32, 33, 34, 125, 126, 313, 314):
            n = hops*256
            out = dual(y[:n], ref[:n], immediate=True, trigger=trigger)
            np.testing.assert_array_equal(out, entire[:n])
        np.testing.assert_array_equal(dual(y, ref, immediate=True),
                                      dual(y, ref, immediate=True, trigger=lambda p, b: False))


if __name__ == "__main__":
    unittest.main()
