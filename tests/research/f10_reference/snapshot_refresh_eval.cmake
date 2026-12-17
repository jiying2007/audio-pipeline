cmake_minimum_required(VERSION 3.16)
set(base "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_return_trace.py")
file(SHA256 "${base}" sha)
if(NOT sha STREQUAL "ce3ac0bea79da380f5301e3b875dea1d77febde2241050de5fb2cf200f5989d6" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 302 evaluator and fresh destination")
endif()
file(READ "${base}" code)
string(REPLACE "FE-F10-302. First-return confidence, measured before any later erasure." "FE-F10-304. Recovery frame confidence and refresh." code "${code}")
string(REPLACE "9cc0256ae7396b2125f85aff3eb8cb5fe033c2259280cc1c23fdf0d8e3241137" "e789a1da2497902f761005b2e8457ac9177459649fdbce54685c6d39b55e4ea4" code "${code}")
string(REPLACE "33e465ad36ddaea51465f513119b4bdeadd3b3c000e32ca924bae6c8a78e0f07" "9a4cee8c6be68c53137a28636ca23cff4da7902992493de3c802fa8bf21efd9e" code "${code}")
string(REPLACE ".reshape(2)" ".reshape(2, 2)" code "${code}")
string(REPLACE "(4, 198, 199)" "(4, 200, 200+n)" code "${code}")
string(REPLACE "        changed = data.copy()" "        changed = data.copy()\n        if arm == 4:\n            changed[198, 160:] = 123" code "${code}")
string(REPLACE "v[j] != w[j]" "not np.array_equal(v[j], w[j])" code "${code}")
string(REPLACE "    rows, seen, values =" [=[    original = read(302, "22384413ccd7f890d988ccfb249f461655d58928927ff986b95234bd8cfff93c")
    previous = {tuple(r["key"]): r for r in original["rows"]}
    if not original["met"] or set(previous) != set(anchor):
        raise ValueError("reference coverage")
    changed_count = 0
    rows, seen, values =]=] code "${code}")
string(REPLACE "n if i == 2 else None" "n" code "${code}")
string(REPLACE "                rows.append(dict(key=key, **dict(zip(ARMS, v.tolist()))))" [=[                if not np.isin(v[:, 0], (0, 1)).all():
                    raise ValueError("invalid refresh")
                if v[0, 1] != previous[key]["single"]:
                    raise ValueError("single drift")
                if v[1, 1] != previous[key]["double"]:
                    if not v[1, 0]:
                        raise ValueError("unexpected stale read")
                    changed_count += 1
                rows.append(dict(key=key, fresh=v[:, 0].tolist(), **dict(zip(ARMS, v[:, 1].tolist()))))]=] code "${code}")
string(REPLACE "met=min(distinct.values()) >= 2" "changed_count=changed_count, met=changed_count > 0" code "${code}")
file(WRITE "${OUT}" "${code}")
