cmake_minimum_required(VERSION 3.16)
set(base "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_partition_stress.py")
file(SHA256 "${base}" sha)
if(NOT sha STREQUAL "28cd56ccc58bc10594552bac6735b8b2fc35eedfd35123bbdc848c345631705b" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 311 and fresh output")
endif()
file(READ "${base}" code)
string(REPLACE "FE-F10-311." "FE-F10-315." code "${code}")
string(REPLACE "14a8cb630ee0cccdc78bb93d1c02d6f960552cf4ee40b59680e7e958fe9bcb90" "f8abfc3bf2f36ebadb527022c8303c7c3400596b72a8a4e46683344303a63204" code "${code}")
string(REPLACE "bfff8fb7bdf1502d4dd9f12770a8dbe73fad27cab9685d68bf7b188bddf44edb" "4b58384bc5f318c2d6394f1a6542dde89a4faeff8130d19ea64c18639053f67e" code "${code}")
string(REPLACE "read(308, pin)" "read(314, pin)" code "${code}")
string(REPLACE "    sources =" [=[    previous = read(311, "56c47736bdf5fcd8c3b2e917e018478be77a10d361ae249297a788d10dea892b")["rows"]
    controls = {(tuple(r["key"]), r["arm"], r["onset"]): r for r in previous}
    original_views = {(k, a, 2 if a == "single" else 4) for k, a, onset in controls}
    active = set(changed)
    changed = sorted(active | original_views)
    if len(controls) != 24 or len(original_views) != 6 or len(changed) != 8:
        raise ValueError("union coverage")
    sources =]=] code "${code}")
string(REPLACE "            if np.array_equal(b, c):" "            if np.array_equal(b, c) == ((k, a, i) in active):" code "${code}")
string(REPLACE "            rows.append(dict(key=k," [=[            status = "added"
            if (k, a, i) in original_views:
                anchor = controls[k, a, onset]
                if digest(buf) != anchor["mix"] or p != anchor["baseline"]:
                    raise ValueError("replay drift")
                status = "retained" if (k, a, i) in active else "removed"
            if status == "removed" and not np.array_equal(u, v):
                raise ValueError("unstable fallback")
            rows.append(dict(status=status, key=k,]=] code "${code}")
string(REPLACE "len(rows) != 24" "len(rows) != 32" code "${code}")
file(WRITE "${OUT}" "${code}")
