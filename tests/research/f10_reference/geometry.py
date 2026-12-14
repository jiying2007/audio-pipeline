"""GEOMETRY-11. Exercise new builds and explicit/cached module selections."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]


def verify(folder, backend):
    for args, expected in (
        ([], 1),
        (["-DAP_BUILD_MAX_MIC_CHANNELS=1"], None),
        (["-UAP_MODULES"], 0),
        (["-DAP_MODULES=RESAMPLER,HPF,bf"], None),
        (["-DAP_MODULES=RESAMPLER,HPF"], 0),
        (["-DAP_BUILD_MAX_MIC_CHANNELS=2", "-UAP_MODULES"], 1),
    ):
        result = subprocess.run(["cmake", "-S", str(ROOT), "-B", str(folder),
                                 "-DAP_AEC_BACKEND=" + backend, *args],
                                capture_output=True, text=True, timeout=60)
        if expected is None:
            if not result.returncode or "BF requires AP_BUILD_MAX_MIC_CHANNELS=2" not in result.stderr:
                raise ValueError((args, result.stderr))
            continue
        result.check_returncode()
        header = folder / "generated/audio_pipeline/audio_pipeline_build.h"
        if f"#define AP_HAVE_MODULE_BF {expected}" not in header.read_text().splitlines():
            raise ValueError("unexpected BF capability")


def benchmark(folder, backend, mono):
    channels = 1 if mono else 2
    subprocess.run(["cmake", "-S", str(ROOT), "-B", str(folder),
                    "-DCMAKE_BUILD_TYPE=Release", "-DAP_STRICT_WARNINGS=ON",
                    "-DAP_AEC_BACKEND=" + backend, f"-DAP_BUILD_MAX_MIC_CHANNELS={channels}",
                    "-DAP_BUILD_MAX_INTERNAL_RATE_HZ=" + ("8000" if mono else "16000")],
                   check=True, stdout=subprocess.DEVNULL, timeout=60)
    subprocess.run(["cmake", "--build", str(folder), "--target", "ap_bench", "--parallel", "4"],
                   check=True, stdout=subprocess.DEVNULL, timeout=180)
    for args, rate, count in (([], 16000, channels), (["active", "16000", "1"], 16000, 1),
                              (["active", "16000", "2"], 16000, 2), (["idle", "8000", "1"], 8000, 1)):
        p = subprocess.run([str(folder / "ap_bench"), "1", "0", "0", *args],
                           capture_output=True, text=True, timeout=30)
        if count > channels:
            if p.returncode != 2 or p.stdout:
                raise ValueError("unsupported channels not rejected")
            continue
        p.check_returncode()
        values = dict(item.split("=", 1) for item in p.stdout.split())
        if (int(values["frames"]), int(values["sample_rate_hz"]), int(values["mic_channels"])) != (100, rate, count):
            raise ValueError("benchmark geometry mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench", action="store_true")
    options = parser.parse_args()
    for name in ("MDF", "NLMS"):
        with tempfile.TemporaryDirectory() as build:
            verify(Path(build), name)
            print(name, "6/6")
        if options.bench:
            for single in (True, False):
                with tempfile.TemporaryDirectory() as build:
                    benchmark(Path(build), name, single)
                    print(name, "mono" if single else "dual", "4/4")
