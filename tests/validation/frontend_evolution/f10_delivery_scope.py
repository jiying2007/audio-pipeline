"""Verify the fixed F10 research import separately from unrelated AEC3 runs."""
import hashlib
import subprocess
import sys

MEMBER = "tests/validation/frontend_evolution/f10_delivery_scope.py"
PREFIX = b'EXPECTED = "'
EXPECTED = "6ea4e482a713a4f84240e1d3d732681dab07c84d8c15fa5c1883eb96b9ab4ba3"


def inventory(changes):
    digest = hashlib.sha256()
    for path, (before, after) in sorted(changes.items()):
        if after is None:
            raise ValueError("F10 deletion")
        if path == MEMBER:
            if before is not None or after.count(PREFIX + EXPECTED.encode() + b'"') != 1:
                raise ValueError("F10 unexpected scope registration")
            after = after.replace(PREFIX + EXPECTED.encode(), PREFIX + b"0" * 64)
        digest.update(path.encode() + b"\0")
        for data in (before, after):
            digest.update(b"-" if data is None else hashlib.sha256(data).digest())
    return digest.hexdigest()


def verify(changes, root):
    if inventory(changes) != EXPECTED:
        raise ValueError("F10 unregistered change or mixed research scope")
    for path, (_, after) in changes.items():
        current = root / path
        if current.is_symlink() or current.read_bytes() != after:
            raise ValueError("F10 checkout mismatch: " + path)
    # No results are inherited from other experiments. The ordinary Verify
    # gates still execute the exact-head builds and scientific controls.
    subprocess.run([sys.executable, "-B", "tools/codex_assets/f10_power_delivery_check.py",
                    "--scope", "original"], cwd=root, check=True, timeout=60)
