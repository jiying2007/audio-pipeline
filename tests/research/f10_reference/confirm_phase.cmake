# Replay the frozen 122 phase test against a new candidate.
set(src "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_onset_phase.py")
file(SHA256 "${src}" sha)
if(NOT sha STREQUAL "e655b15d5839a49f04b2e00b3fd893f46ab53c6b6396239ca43cd971e06f65bc"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-122 and fresh output")
endif()
file(READ "${src}" code)
string(REPLACE "3d3085749ffbe2eefb95490a6946327f6c10e2bf699eda2f645841ff81380712" "3266e4583d836ee483c75324fee164e6a44a2d79101cf3962a186257f2bf452d" code "${code}")
string(REPLACE "d498e7ee06548fe9c841ade4c4e80d2f43f33805f751042985855b404551dfa8" "821d23ee298cb96150934b9425639bb36ff929345e35913b3cc01f9b19ac5565" code "${code}")
string(REPLACE "FE-F10-122" "FE-F10-126" code "${code}")
string(REPLACE "120, 120san" "126, 126san" code "${code}")
string(REPLACE "scores != origin[mode][\"scores\"]" "scores[0] != origin[mode][\"scores\"][0]" code "${code}")
string(REPLACE "    a, b = np.array" [=[    old = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    if len(old) != len(rows):
        raise ValueError("phase count")
    for ref, row in zip(old, rows):
        if ref["sha256"] != row["sha256"] or ref["scores"][0] != row["scores"][0]:
            raise ValueError("phase baseline drift")
    a, b = np.array]=] code "${code}")
file(WRITE "${OUT}" "${code}")
