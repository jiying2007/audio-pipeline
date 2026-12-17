"""Negative cases for independent meeting transfer."""
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from meeting_transfer import FRAMES, evaluate, first_window, local_ids, reasons


class MeetingTransferTest(unittest.TestCase):
    def test_exact_window(self):
        a = np.ones(FRAMES+201, bool)
        b = np.zeros_like(a)
        b[FRAMES] = True
        a[-50:] = False
        self.assertEqual(first_window(a, b), FRAMES+1)
        a[-51] = False
        self.assertIsNone(first_window(a, b))
        with self.assertRaises(ValueError):
            first_window(a, b[:-1])

    def test_exclusion(self):
        x = np.ones(FRAMES+199, bool)
        self.assertIsNone(first_window(x, ~x))
        x = np.ones(FRAMES+400, bool)
        self.assertIsNone(first_window(x, x))

    def test_speaker_integrity(self):
        root = ET.Element("root")
        m = ET.SubElement(root, "meeting", observation="test")
        for s in "ABCD":
            ET.SubElement(m, "speaker", nxt_agent=s, global_name=s)
        seen = set()
        self.assertEqual(local_ids(root, "test", seen), "ABCD")
        with self.assertRaises(ValueError):
            local_ids(root, "test", seen)
        m[0].set("global_name", "D")
        with self.assertRaises(ValueError):
            local_ids(root, "test", set())
        m[0].set("nxt_agent", "B")
        with self.assertRaises(ValueError):
            local_ids(root, "test", set())

    def test_gates(self):
        peaks = np.full(400, np.nan)
        peaks[182:184] = 6
        peaks[201:204] = [4, 6.5, 7]
        first = np.zeros(400, bool)
        first[200:204] = True
        actual = np.zeros(400, bool)
        actual[203] = True
        self.assertEqual(reasons(peaks, first, actual),
                         dict(no_current=1, no_previous=1, stable=1, passed=1))
        actual[202] = True
        with self.assertRaises(ValueError):
            reasons(peaks, first, actual)

    def test_zero(self):
        with self.assertRaises(ValueError):
            list(evaluate({}, "empty", np.zeros(32000)))


if __name__ == "__main__":
    unittest.main()
