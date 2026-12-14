"""Boundary and rejection cases for FE-F10-14."""
import io
from pathlib import Path
import unittest
import wave

import numpy as np

from meeting import checked, compare, labels, prefix


class MeetingTest(unittest.TestCase):
    def test_union(self):
        y, zero = labels([
            b'<r><w starttime=".005" endtime=".025">a</w><w punc="true">!</w></r>',
            b'<r><w starttime=".015" endtime=".035">b</w>'
            b'<w starttime=".035" endtime=".035">c</w><gap/></r>'])
        self.assertEqual(np.flatnonzero(y).tolist(), [0, 1, 2])
        self.assertEqual(zero, 1)

    def test_bad_time(self):
        for times in ["", 'starttime="x"', 'starttime="NaN"', 'starttime="-1"',
                      'starttime="1.1"', 'starttime="Infinity"']:
            with self.assertRaises(ValueError):
                labels([f'<w {times} endtime="1">x</w>'])

    def test_reject(self):
        empty, _ = labels([])
        for y in [empty, ~empty, np.array([True, False])]:
            with self.assertRaises(ValueError):
                compare(y, empty, empty)
        with self.assertRaises(ValueError):
            checked(Path(__file__))

    def test_audio(self):
        for rate in [16000, 48000]:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as f:
                f.setparams((1, 2, rate, 0, "NONE", ""))
                f.writeframes(bytes(320))
            buf.seek(0)
            with self.assertRaises(ValueError):
                prefix(buf)

    def test_transitions(self):
        y = np.array([True, True, False, False, False])
        on = np.array([True, False, True, True, False])
        result = compare(y, ~on, on)
        self.assertEqual([result[k] for k in ("added_tp", "lost_tp", "added_fp", "lost_fp")],
                         [1, 1, 2, 1])
        self.assertEqual(result["on"]["false_positive_rate"], 2/3)


if __name__ == "__main__":
    unittest.main()
