"""FE-F10-29. Cross-check pinned research observations, not product approval."""
import hashlib
from itertools import product
import json
import math

from joint_review import ROOT, gap, indexed, load, require, review

DIGESTS = {
    23: "9ae2e08cf7b714d8fb9ad4f044313cf4f82838864856dd40b2758c026acc1c07",
    25: "e4785676f49cc73278d79fd59182a60f72b3dbe7d96c950783428a5f6268813b",
    26: "d32b3a6991bb9c4e324f012874ebbad5846bc068273d86702a20cf7c429dcc1a",
    27: "e15e65d78f6adaf0149f4bfdd1d898c736528685e0d1c895b4966ad52ec31eb4",
    28: "fa69c791562890f298902d83c1020fe91f1e774e831b81f7ef491eb2b1abbf3c",
}
LENGTHS = (1, 2, 3, 10, 100)
CASES = (3, 4, 7, 8, 11, 12, 15, 16)


def read():
    data = load()
    for n, digest in DIGESTS.items():
        raw = (ROOT/f"FE_F10_{n}.results.json").read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest)
        data[n] = json.loads(raw)
    return data


def spatial(data):
    q = data[23]["quarter"]
    regular = q["regular"]
    dev = indexed(regular["development"], ("case", "window"),
                  product((5, 13), ("primary", "alternate")))
    require(set(regular["synthetic"]) == {"silence", "impulse", "independent", "same", "opposite"})
    checks = list(regular["synthetic"].values())+list(dev.values())+regular["external"]
    for r in dev.values():
        require(min(r["attenuation_db"]) >= 3)
        checks += list(indexed(r["injections"], ("scale", "lag"),
                               product((1, .5), range(3))).values())
    require(len(checks) == 177 and regular["numerical"] and q["numerical"])
    require(all(0 <= r["max_abs"] <= .1 and r["numerical"] and
                0 <= r.get("db_error", 0) <= .001 for r in checks))
    limits = {(p, 32767, 32767) for p in (128, 1024, 8192, 32767)}
    limits.update(product((128, 1024), (32767,), (32766,)))
    limits.update(product((128, 1024), (32766,), (32767,)))
    boundary = indexed(q["margin"], ("peak", "idle", "level"), limits)
    require(all(0 <= r["after"] <= .1 for r in boundary.values()))
    long = data[23]["pressureQuarter"]["rows"]
    require(set(long) == {"same", "opposite", "single", "varying"})
    require(all(0 <= r["packed"]["max_abs"] <= .1 for r in long.values()))
    sizes = []
    for backend in ("qmdf", "qnlms"):
        obj = data[23]["arm"][backend]
        sizes.append(int(obj["state"][0].split()[1], 16))
        require(int(obj["size"].splitlines()[1].split()[0]) == 4756)
        require("f10_spatial_process\t192\tstatic" in obj["stack"])
    require(sizes == regular["size"] == [51600]*2 and 64720-max(sizes) >= 12288)
    result = {}
    speakers = [m+"."+s for m, s in product(("ES2004a", "IS1009a", "TS3003a"), "ABCD")]
    for label, rows in (("quarter", regular["external"]), ("D", data[25]["externalD"]["rows"]),
                        ("W", data[25]["externalW"]["rows"])):
        table = indexed(rows, ("case", "source", "peak", "lag"),
                        product((5, 13), speakers, (750, 3000), range(3)))
        require(all(math.isfinite(r["delta"]) and r["met"] == (r["delta"] >= -.3)
                    for r in table.values()))
        failed = sorted(k for k, r in table.items() if not r["met"])
        require(failed == [(13, "TS3003a.C", 750, i) for i in range(3)])
        result[label] = len(table)-len(failed)
    for label in ("D", "W"):
        windows = indexed(data[25][label]["rows"], ("case", "start"), product((5, 13), (4, 5)))
        for window in windows.values():
            trials = indexed(window["trials"], ("lag", "scale", "kind"),
                             product(range(3), (1, .5), ("mid", "original")))
            require(min(window["drop"]) >= 3 and all(t["delta"] >= -.3 for t in trials.values()))
        for source, expected in ((data[25][label]["stress"], 0),
                                 (data[25]["imbalance"+label], 4 if label == "W" else 0)):
            views = indexed(source, ("case", "start", "lag"), product((5, 13), (4, 5), (-1, 1)))
            require(sum(r["mid_drop"][2] >= 3 for r in views.values()) == expected)
    return dict(ami_pass=result, state=sizes, numerical=177, boundary=8, long_streams=4)


def recovery(data):
    expected = list(product(CASES, (0, 1), LENGTHS))
    keys = ("case", "channel", "frames")
    control = indexed(data[15]["gap"]["rows"], keys, expected)
    swaps = indexed(data[27]["swaps"], keys, expected)
    result = {}
    for tag, variant in (("R", data[26]["R"]), ("D", data[26]["D"]), ("B", data[26]["B"]),
                         ("P", data[27]["prediction"])):
        rows = indexed(variant["rows"], keys, expected)
        groups = indexed(variant["groups"], ("channel", "frames"), product((0, 1), LENGTHS))
        passed = []
        for ch, n in groups:
            values = [gap(rows[i, ch, n]["total"]) for i in CASES]
            ok = min(values) <= -1 and max(values) <= .3
            require(ok == groups[ch, n]["met"])
            if ok:
                passed.append((ch, n*10))
        require(variant["met"] == (len(passed) == 10))
        result[tag] = passed
    require([len(result[t]) for t in "RDBP"] == [4, 6, 8, 4])
    bounded = indexed(data[26]["B"]["rows"], keys, expected)
    for k, r in swaps.items():
        for window in ("early", "late", "total"):
            require(r[window]["adaptive"][0] == control[k][window]["pause"])
            require(r[window]["bounded"] == bounded[k][window]["pause"])
        require(r["late"]["frozen"][2] == 0)
    return result


def paths(data):
    modes = ("normal", "silence", "absent", "reset", "late", "timed", "skip", "catchup")
    result = {}
    for build in ("release", "sanitized"):
        observed = data[28][build]
        require(not observed["zero_drops"])
        for backend in ("MDF", "NLMS"):
            rows = observed["rows"][backend]
            require(set(rows) == {f"{m}_{d}" for m, d in product(modes, (0, 20))})
            for d in (0, 20):
                absent, silence, reset = (rows[f"{m}_{d}"] for m in ("absent", "silence", "reset"))
                require(all(absent[k] == silence[k] for k in ("ids", "written", "far", "dt")))
                require(absent["events"]["missing"] == 1 and silence["events"]["missing"] == 0)
                require(reset["gap"] == 3 and reset["resets"] == 1 and reset["written"][5] == 160)
                require(rows[f"skip_{d}"]["written"][5] == 800)
                require(rows[f"catchup_{d}"]["written"][6] == 1120)
                require(rows[f"late_{d}"]["ids"][6+d//10] == 6)
                require(rows[f"timed_{d}"]["ids"] == list(range(12)))
            pairs = observed["pairs"][backend]
            require(set(pairs) == {"on_time", "late_1", "late_2", "expired", "lost", "silence"})
            for name, r in pairs.items():
                expected = [0, 0]+list(range(1, 11))
                if name in ("lost", "expired", "silence"):
                    expected[7] = 0
                require(r["ids"] == expected and r["pcm_equal"])
            dropped = sum(r["events"]["dropped"] for r in rows.values())
            require(dropped > 0)
            result[build+"_"+backend] = dict(pairs=len(pairs), dropped=dropped)
    return result


def audit(data):
    return dict(original=review(data), spatial=spatial(data),
                recovery=recovery(data), render=paths(data))


if __name__ == "__main__":
    result = audit(read())
    for change in ("remove", "duplicate", "verdict", "resource", "event", "limit"):
        data = read()
        rows = data[25]["externalW"]["rows"]
        if change == "remove":
            rows.pop()
        elif change == "duplicate":
            rows[-1] = rows[0]
        elif change == "verdict":
            data[27]["prediction"]["met"] = True
        elif change == "resource":
            data[23]["arm"]["qmdf"]["state"][0] = "00000000 00020000 b stream"
        elif change == "event":
            data[28]["release"]["zero_drops"] = True
        else:
            data[23]["quarter"]["margin"][0]["after"] = .101
        try:
            audit(data)
        except ValueError:
            continue
        raise ValueError("accepted invalid evidence: "+change)
    print(json.dumps(result, allow_nan=False))
