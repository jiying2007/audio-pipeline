"""Run with F10_BUILD pointing to the two built runners."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import wave

import numpy as np

from .f10_wav import convert, read_pcm
from .f10_joined import front


def write(path, pcm, rate=16000):
    with wave.open(str(path), "wb") as f:
        f.setparams((pcm.shape[1], 2, rate, len(pcm), "NONE", ""))
        f.writeframes(pcm.astype("<i2").tobytes())


@unittest.skipUnless(os.environ.get("F10_BUILD"), "build the research runners first")
class WavTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.build = Path(os.environ["F10_BUILD"]).resolve()
        self.mic, self.ref, self.out = (Path(tmp.name)/name for name in ("mic.wav", "ref.wav", "out.wav"))

    def test_echo_and_tail(self):
        rng = np.random.default_rng(538)
        n = 16257
        ref = rng.integers(-2000, 2000, n, dtype=np.int16)
        mic = rng.integers(-100, 100, (n, 2), dtype=np.int16)
        mic[96:] += ref[:-96, None]//2
        mic[-1] = 12000
        write(self.mic, mic)
        write(self.ref, ref[:, None])
        total = ((n+255)//256+2)*256
        x = np.zeros((total, 2), "<i2")
        x[:n] = mic
        render = np.zeros(total, "<i2")
        render[:n] = ref
        mono = front(x, render)
        for mode in (529, 537):
            out = self.out.with_name(f"{mode}.wav")
            self.assertEqual(convert(self.mic, self.ref, out, self.build, mode), n)
            actual = read_pcm(out, 1)[:, 0]
            self.assertEqual(len(actual), n)
            self.assertGreater(abs(int(actual[-1])), 1000)
            channels = [mono, render]
            if mode == 537:
                channels.extend([x[:, 0], x[:, 1]])
            packet = b"".join(ch[i:i+256].tobytes() for i in range(0, total, 256) for ch in channels)
            old = os.environ.get("F10_ORIGINAL")
            exe = Path(old)/f"port{mode}"/"gain" if old else self.build/f"f10_run_{mode}"
            raw = subprocess.run([str(exe)], input=packet, capture_output=True, check=True).stdout
            np.testing.assert_array_equal(actual, np.frombuffer(raw, "<i2")[512:512+n])

    def test_exact_and_short(self):
        for n in (1, 256, 257):
            write(self.mic, np.full((n, 2), 1000))
            out = self.out.with_name(f"{n}.wav")
            convert(self.mic, None, out, self.build, 529)
            self.assertEqual(len(read_pcm(out, 1)), n)
            with self.assertRaises(FileExistsError):
                convert(self.mic, None, out, self.build, 529)

    def test_reject_bad_audio(self):
        write(self.ref, np.zeros((256, 1)))
        for n, ch, rate in ((257, 2, 16000), (256, 1, 16000), (256, 2, 8000), (0, 2, 16000)):
            write(self.mic, np.zeros((n, ch)), rate)
            with self.assertRaises(ValueError):
                convert(self.mic, self.ref, self.out, self.build, 537)
            self.assertFalse(self.out.exists())
