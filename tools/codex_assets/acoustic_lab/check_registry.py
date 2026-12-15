"""Read-only verification of acoustic research records and frozen inputs."""

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXPERIMENTS = ROOT / "research/experiments"
REGISTRY = EXPERIMENTS / "registry.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked(path, digest=None):
    target = (ROOT / path).resolve()
    require(not Path(path).is_absolute() and target.relative_to(ROOT).as_posix() == path
            and target.is_file(), f"invalid path: {path}")
    if digest is not None:
        require(hashlib.sha256(target.read_bytes()).hexdigest() == digest, f"SHA256: {path}")
    return target


def pinned(record):
    require(re.fullmatch("[a-f0-9]{64}", record["sha256"]), "invalid digest")
    return checked(record["path"], record["sha256"])


def verify(data):
    require(data["version"] == 1, "unknown registry version")
    legacy = json.loads(pinned(data["legacy"]).read_text(encoding="utf-8"))
    for path, digest in legacy["sources"].items():
        pinned({"path": path, "sha256": digest})

    model = data["model"]
    source = model["source"]
    require(source in legacy["sources"], "unbound weights")
    original = checked(source).read_text().splitlines()[3:]
    current = pinned(model).read_text().splitlines()[3:]
    require(current == [line.replace("fe512_", "detector_") for line in original],
            "weights differ from frozen input")

    presets = json.loads((ROOT / "research/CMakePresets.json").read_text())["configurePresets"]
    profiles = {p["name"] for p in presets}
    require(all(p["cacheVariables"]["ACOUSTIC_PROFILE"] == p["name"] for p in presets),
            "preset mismatch")
    seen = set()
    studies = set()
    for study in data["studies"]:
        name = study["id"]
        require(name not in studies and re.fullmatch("[a-z0-9_-]+", name), "invalid study")
        studies.add(name)
        require(study["profile"] in profiles, "unknown profile")
        require(study["status"] in {"baseline", "candidate", "exploratory", "quality-regression"},
                "unknown status")
        require(study["documents"] and study["evidence"], "empty study")
        files = [checked(path) for path in study["documents"]]
        for item in study["evidence"]:
            result = pinned(item)
            require(result.suffix == ".json", "expected JSON evidence")
            json.loads(result.read_text(encoding="utf-8"))
            files.append(result)
        require(all(path.endswith(".md") for path in study["documents"]), "expected Markdown")
        for path in files:
            require(path.parent == EXPERIMENTS / name and path not in seen, f"misfiled: {path}")
            seen.add(path)
    actual = {p for p in EXPERIMENTS.rglob("*") if p.suffix in {".md", ".json"}} - {REGISTRY}
    require(actual == seen, f"coverage mismatch: {actual ^ seen}")
    for doc in (ROOT / "research").rglob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            if not link.startswith(("#", "https://", "http://")):
                target = (doc.parent / link.split("#")[0]).resolve()
                target.relative_to(ROOT)
                require(target.exists(), f"broken link in {doc}: {link}")
    return len(studies), len(seen), len(legacy["sources"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="verify only (default)")
    parser.parse_args()
    print("studies=%d records=%d historical_sources=%d" % verify(json.loads(REGISTRY.read_text())))
