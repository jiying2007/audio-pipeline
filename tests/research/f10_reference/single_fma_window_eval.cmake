cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "471d135e99546d1679fe20890433d7aeb6f7a243879d4faab4b817cff47b8eb1" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 337 evaluator and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-337." "FE-F10-342." code "${code}")
string(REPLACE "probe, fused, pin" "probe, fused, windowed, pin" code "${code}")
string(REPLACE "\"probe\", \"fused\"" "\"probe\", \"fused\", \"windowed\"" code "${code}")
string(REPLACE "    prior = {" [=[    programs.append((windowed, Path(str(windowed)+"san")))
    if [digest(p.read_bytes()) for p in programs[-1]] != [
            "0415b3614cc6ff9e6b1e7791c9014de4651aef807e50e158b44538252f0a6f1a",
            "52fe7fa774a43edf2ceb409ff9f97a9b83c5e45ced636d08b2ef3965e99a0e8a"]:
        raise ValueError("window identity")
    prior = {]=] code "${code}")
string(REPLACE "max_workers=3" "max_workers=4" code "${code}")
string(REPLACE "            u, original, v = pair" [=[            u, original, full, v = pair
            expected = u[2].copy().ravel()
            expected[end*160+448:end*160+640] = full[2].ravel()[end*160+448:end*160+640]
            if expected.tobytes() != v[2].tobytes() or original[4].tobytes() != v[4].tobytes():
                raise ValueError("window drift")
            pair = [u, original, v]]=] code "${code}")
file(WRITE "${OUT}" "${code}")
