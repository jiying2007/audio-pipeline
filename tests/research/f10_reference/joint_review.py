"""Frozen FE-F10-20 cross-batch review. Success verifies evidence, not sound quality."""
import hashlib
from itertools import product
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1"
PINS = {
    15: "d6472de9c0a7d750a94a26d51ce68e21b435ebcca48e3fbd4feb84661621fe4a",
    18: "d7c5b548e0fb30f1caa8006fa172504b146b2a3d0670fa53d09a466749a03f93",
    19: "12cf4e58ee30f849f5c265e29e50961847640d3ff526f17b3082732fc990478d",
    20: "2138177ed35cd35955f1e09c6015839e850837f9cab6e108ae26903c5713520e",
}


def require(ok):
    if not ok:
        raise ValueError("inconsistent frozen evidence")


def load():
    data = {}
    for n, digest in PINS.items():
        raw = (ROOT/f"FE_F10_{n}.results.json").read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest)
        data[n] = json.loads(raw)
    return data


def indexed(rows, keys, expected):
    table = {tuple(r[k] for k in keys):r for r in rows}
    require(len(rows) == len(table) and set(table) == set(expected))
    return table


def gap(e):
    d = 10*math.log10(e["pause"]/e["zero"])
    require(math.isclose(d, e["delta_db"], abs_tol=1e-10))
    return d


def review(data):
    a, b, c, d = (data[n] for n in PINS)
    require(len({x["base"] for x in data.values()}) == 1)
    require(b["sha256"]["tests/research/f10_reference/replay.c"] ==
            c["sha256"]["tests/research/f10_reference/replay.c"])
    require(c["sha256"]["tests/research/f10_reference/online.py"] ==
            d["sha256"]["tests/research/f10_reference/online.py"])
    lengths = (1, 2, 3, 10, 100)
    ids = (3, 4, 7, 8, 11, 12, 15, 16)
    dev = indexed(a["gap"]["rows"], ("case","channel","frames"), product(ids, (0,1), lengths))
    far = [r for r in a["external"]["rows"] if r["scenario"].startswith("aec-farend-")]
    names = {r["case"] for r in far}
    require(len(names) == 4)
    ext = indexed(far, ("case","frames"), product(names, lengths))
    passed = []
    for n in lengths:
        for ch in (0, 1):
            values = [gap(dev[i,ch,n]["total"]) for i in ids]
            require(max(values) <= .3 and min(values) <= -1)
        values = [gap(ext[i,n]["total"]["candidate"]) for i in names]
        if max(values) <= .3 and min(values) <= -1:
            passed.append(n)
    require(passed == [10, 100])
    for backend in ("mdf","nlms"):
        rows = indexed(b["moving"][backend]["rows"], ("profile","scene"),
                       product(("call","assistant"), ("echo","jump","tone","double","weak")))
        for (_, scene), row in rows.items():
            base, cand = row["baseline"], row["candidate"]
            for win in ("onset","late"):
                if scene in ("double","weak"):
                    require(cand[win]["relative_error"] <= base[win]["relative_error"])
                else:
                    require(cand[win]["power"] <= base[win]["power"]*10**.03)
            if scene == "weak":
                require(cand["late"]["projection"]-base["late"]["projection"] >= .03)
            require(row["met"])
    speakers = [m+"."+s for m,s in product(("ES2004a","IS1009a","TS3003a"), "ABCD")]
    ami = indexed(c["speech"]["ami"], ("source","peak","backend","profile"),
                  product(speakers, (750,3000), ("MDF","NLMS"), ("call","assistant")))
    active = [r["source"] for r in ami.values() if r["moving"]["extra"]]
    require(active == ["IS1009a.C"]*6)
    keys = ("case","source","peak","lag")
    expected = list(product((5,13), speakers, (750,3000), range(3)))
    old = indexed(c["external"]["rows"], keys, expected)
    new = indexed(d["comparison"]["external"], keys, expected)
    failed = []
    for k in expected:
        before, after = old[k]["mean"], new[k]
        require(abs(before["delta"]-after["delta"]) <= .001 and after["max_abs"] <= .1)
        require((before["delta"] >= -.3) == before["met"] == after["met"] == (after["delta"] >= -.3))
        if not after["met"]:
            failed.append(k)
    require(failed == [(13,"TS3003a.C",750,i) for i in range(3)])
    return dict(far_pass_ms=[n*10 for n in passed], moving_triggered=len(active), retained=failed)


if __name__ == "__main__":
    data = load()
    result = review(data)
    for change in ("remove", "duplicate", "verdict", "identity"):
        modified = load()
        rows = modified[20]["comparison"]["external"]
        if change == "remove":
            rows.pop()
        elif change == "duplicate":
            rows[-1] = rows[0]
        elif change == "verdict":
            rows[0]["met"] = not rows[0]["met"]
        else:
            modified[19]["sha256"]["tests/research/f10_reference/online.py"] = "changed"
        try:
            review(modified)
        except ValueError:
            continue
        raise ValueError("accepted invalid evidence: "+change)
    print(json.dumps(result, sort_keys=True))
