"""Verify the original F10 development recordings against the replay receipt."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    here = Path(__file__).resolve()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio-root", type=Path, default=here.parents[4] / "tests/audio")
    args = parser.parse_args()
    root = args.audio_root.resolve()
    receipt = json.loads(here.with_name("recording-verification.json").read_text(encoding="utf-8"))
    checked = 0
    failures = []
    for case in receipt["cases"]:
        for name, expected in case["original_sha256"].items():
            relative = Path(case["id"]) / name
            try:
                source = (root / relative).resolve()
                source.relative_to(root)
                actual = hashlib.sha256(source.read_bytes()).hexdigest()
            except (OSError, ValueError) as exc:
                failures.append(f"{relative}: {exc}")
                continue
            if actual != expected:
                failures.append(f"{relative}: SHA-256 mismatch")
            checked += 1
    if failures:
        parser.exit(1, "\n".join(failures) + "\n")
    print(f"Verified {checked} source files across {len(receipt['cases'])} F10 development cases.")


if __name__ == "__main__":
    main()
