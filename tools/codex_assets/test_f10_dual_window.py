"""Checks on the causal output contract of the F10 dual window experiments."""
import unittest

import numpy as np

from .f10_dual_window import bands, dual
from .f10_joined import front, transitions


class WindowTests(unittest.TestCase):
    def test_prefix_and_alignment(self):
        mic, ref, _ = transitions(499)
        y = front(mic, ref)
        for options in ({}, {"union": True}, {"union": True, "fade": True},
                        {"immediate": True}):
            delay = 512 if options.get("fade") else 256
            result = dual(y, ref, **options)
            self.assertEqual(result.shape, y.shape)
            np.testing.assert_array_equal(result[:delay], 0)
            for hops in (32, 33, 122, 125, 126, 127, 313, 314):
                n = 256*hops
                np.testing.assert_array_equal(dual(y[:n], ref[:n], **options), result[:n])
            np.testing.assert_array_equal(dual(y, np.ones_like(ref), **options)[delay:], y[:-delay])

    def test_invalid(self):
        for a, b in [(257, 257), (256, 512), (0, 256)]:
            with self.assertRaises(ValueError):
                dual(np.zeros(a), np.zeros(b))

    def test_matching_bands(self):
        short = np.ones(129)
        long = np.ones(257)
        short[11:14] = 50
        long[22:28] = 50
        a = bands(short, np.ones_like(short), 3)
        b = bands(long, np.ones_like(long), 6)[::2]
        self.assertEqual(a.shape, b.shape)
        np.testing.assert_array_equal(a, b)
        self.assertTrue(a[6])

    def test_reset(self):
        y = np.zeros(36*256, dtype=np.int16)
        y[-512:] = 32767
        ref = np.zeros_like(y)
        np.testing.assert_array_equal(dual(y, ref), dual(y, ref))


if __name__ == "__main__":
    unittest.main()
