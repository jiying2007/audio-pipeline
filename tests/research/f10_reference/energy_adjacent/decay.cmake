cmake_minimum_required(VERSION 3.16)
set(source "${CMAKE_CURRENT_LIST_DIR}/../../../../tools/codex_assets/f10_sparse_pair.py")
file(SHA256 "${source}" digest)
if(EXISTS "${OUT}" OR NOT digest STREQUAL "8e14ada38316307dadc3143a04d61479af8bb1f029ee30b51b8d3ee3ccef2294")
    message(FATAL_ERROR "Expected frozen 264 source and fresh output")
endif()
file(READ "${source}" code)
string(REPLACE "FE-F10-264" "FE-F10-265" code "${code}")
string(REPLACE "y = capture(x)" [=[x[48000:] = np.rint(x[48000:]/4)
                    y = capture(x)]=] code "${code}")
string(REPLACE "    return dict(met=" [=[    prior = evidence("264.results", "1af4a6d3f5df4d019643c660ee89f0e03d5c35aaf9cb09096038672e4d8cc172")["development"]["rows"]
    keys = ("backend", "scene", "length", "sign")
    if len(rows) != 24 or len(prior) != 24 or any(
            any(a[k] != b[k] for k in keys) or a["windows"][0] != b["windows"][0]
            for a, b in zip(rows, prior)):
        raise ValueError("onset drift")
    return dict(met=]=] code "${code}")
file(WRITE "${OUT}" "${code}")
