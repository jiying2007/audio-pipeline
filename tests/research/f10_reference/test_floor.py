"""Check that an apparently better score cannot hide an invalid first update."""
import unittest

import numpy as np

from floor_eval import audit, negative


class FloorTest(unittest.TestCase):
    def setUp(self):
        self.b = np.array([[.01, 3, .2, 1, .011, 7], [.011, 2, .1, 1, .012, 8.]])
        self.v = self.b.copy()
        self.v[0, 4] = self.v[1, 0] = .01

    def test_eligible(self):
        self.assertEqual(audit(self.b, self.v, "hold"), 0)
        self.assertEqual(audit(self.b, self.v, "slow"), 0)
        self.assertIsNone(audit(self.b, self.b, "fast"))
        self.b[0, 2] = self.v[0, 2] = float(np.float32(.35))
        self.assertEqual(audit(self.b, self.v, "fast"), 0)

    def test_invalid_gate(self):
        with self.assertRaises(ValueError):
            audit(self.b, self.v, "fast")
        for col, value in [(1, 0), (5, 8.)]:
            b, v = self.b.copy(), self.v.copy()
            b[0, col] = v[0, col] = value
            with self.assertRaises(ValueError):
                audit(b, v, "hold")

    def test_bad_observation(self):
        for i, j in [(0, 2), (1, 0), (0, 4)]:
            v = self.v.copy()
            v[i, j] += .001
            with self.assertRaises(ValueError):
                audit(self.b, v, "slow")

    def test_negative_prefix(self):
        for seed in (151, 152):
            x, y = (negative(seed, tone) for tone in (False, True))
            self.assertEqual(len(x), 256000)
            self.assertEqual(x[:64000], y[:64000])
            self.assertNotEqual(x[64000:], y[64000:])


if __name__ == "__main__":
    unittest.main()
