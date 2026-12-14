"""Summarize production C lines from fresh GCC coverage builds, including unity builds."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]


def coverage(build):
    files = {str(src.relative_to(ROOT)): {} for src in (ROOT / "src").rglob("*.c")}
    for target in ("audio_pipeline", "audio_pipeline_runtime"):
        notes = list((build / "CMakeFiles" / (target + ".dir")).rglob("*.gcno"))
        if not notes:
            raise ValueError("missing coverage build for " + target)
        for note in notes:
            report = json.loads(subprocess.check_output(["gcov", "-t", "-i", str(note)]))
            for item in report["files"]:
                src = Path(item["file"]).resolve()
                if ROOT not in src.parents:
                    continue
                name = str(src.relative_to(ROOT))
                if name in files:
                    for row in item["lines"]:
                        n = row["line_number"]
                        files[name][n] = files[name].get(n, False) or row["count"] > 0
    if not files["src/core/ap_pipeline.c"] or not files["src/platform/linux/ap_runtime.c"]:
        raise ValueError("missing pipeline or runtime")
    return {name: dict(hit=sum(lines.values()), total=len(lines),
                       missed=sorted(n for n, hit in lines.items() if not hit))
            for name, lines in sorted(files.items())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    print(json.dumps(coverage(parser.parse_args().build.resolve())))
