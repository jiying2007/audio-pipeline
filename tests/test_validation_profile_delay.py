"""Profile-aware alignment anchor for capture-only attribution experiments."""

import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "validation" / "tools"))
import run_validation_engine as engine  # noqa: E402


class ProfileAwareDelayTest(unittest.TestCase):
    def test_helper_uses_declared_delay_for_dsp_profiles(self):
        for profile in ("default", "ns-isolated", None):
            case = {} if profile is None else {"processor_profile": profile}
            self.assertEqual(
                engine.expected_output_delay_samples(case, 10, 16000), 160
            )

    def test_helper_uses_zero_for_passthrough_profiles(self):
        for profile in ("vad-isolated", "agc-isolated", "bf-isolated"):
            self.assertEqual(
                engine.expected_output_delay_samples(
                    {"processor_profile": profile}, 10, 16000
                ),
                0,
            )

    def test_passthrough_output_aligns_at_zero(self):
        rate = 16000
        samples = [
            int(9000.0 * math.sin(math.tau * 440.0 * n / rate))
            for n in range(rate)
        ]
        with tempfile.TemporaryDirectory(prefix="profile-delay-") as temporary:
            root = Path(temporary)
            case_dir = root / "cases"
            case_dir.mkdir()
            (case_dir / "clean.pcm").write_bytes(
                struct.pack("<%dh" % len(samples), *samples)
            )
            corpus_path = root / "corpus.json"
            corpus_path.write_text(json.dumps({"cases": []}), encoding="utf-8")
            case = {
                "case_id": "passthrough",
                "scenario": "capture-clean",
                "split": "validation",
                "sample_rate_hz": rate,
                "mic_channels": 1,
                "clean_near_audio": "cases/clean.pcm",
                "processor_profile": "agc-isolated",
                "expected": {},
            }
            trace = [{"frame": 0, "algorithmic_latency_ms": 10}]
            result = engine.evaluate_case_runtime(
                corpus_path, case, samples, trace,
                {"mic": samples, "render": None},
            )
        metrics = result["metrics"]
        self.assertEqual(metrics["output_alignment_samples"], 0)
        self.assertGreater(metrics["near_si_sdr_db"], 100.0)
        self.assertEqual(result["violations"], [])

    def test_dsp_profile_still_anchors_to_declared_delay(self):
        rate = 16000
        samples = [
            int(9000.0 * math.sin(math.tau * 440.0 * n / rate))
            for n in range(rate)
        ]
        with tempfile.TemporaryDirectory(prefix="profile-delay-") as temporary:
            root = Path(temporary)
            case_dir = root / "cases"
            case_dir.mkdir()
            (case_dir / "clean.pcm").write_bytes(
                struct.pack("<%dh" % len(samples), *samples)
            )
            corpus_path = root / "corpus.json"
            corpus_path.write_text(json.dumps({"cases": []}), encoding="utf-8")
            case = {
                "case_id": "dsp",
                "scenario": "capture-clean",
                "split": "validation",
                "sample_rate_hz": rate,
                "mic_channels": 1,
                "clean_near_audio": "cases/clean.pcm",
                "processor_profile": "default",
                "expected": {},
            }
            trace = [{"frame": 0, "algorithmic_latency_ms": 10}]
            result = engine.evaluate_case_runtime(
                corpus_path, case, samples, trace,
                {"mic": samples, "render": None},
            )
        # Undelayed input anchored at 10 ms can only find a boundary lag; the
        # key assertion is that the anchor is not zero for DSP profiles.
        self.assertNotEqual(result["metrics"]["output_alignment_samples"], 0)


if __name__ == "__main__":
    unittest.main()
