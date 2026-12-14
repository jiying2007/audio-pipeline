cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "09f847edc26c38fe26165910d09692c46b1f2f8aa6f693acd1dfa1466bf535e5" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 315 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-315." "FE-F10-337." code "${code}")
string(REPLACE "base, probe, pin" "base, probe, fused, pin" code "${code}")
string(REPLACE "(\"base\", \"probe\")" "(\"base\", \"probe\", \"fused\")" code "${code}")
string(REPLACE "    old = recovery" [=[    from concurrent.futures import ThreadPoolExecutor
    programs.append((fused, Path(str(fused)+"san")))
    if [digest(p.read_bytes()) for p in programs[-1]] != [
            "cc3cadb376a403ed771c0a0808df9119fa8820462f963b37a03018245e0b0bbc",
            "d3c24a479b7d12d7877017cfb46f269ce9136533de859e9198ac44e23fb14a00"]:
        raise ValueError("fma identity")
    prior = {(tuple(r["key"]), r["arm"], r["onset"]): r for r in
             read(315, "0a86bdabcdf9efdb6c83408730d82df80cbe64b0ab02cf1ce37f30bfe1c2bec9")["rows"]}
    old = recovery]=] code "${code}")
string(REPLACE [=[            pair = []
            for normal, san in programs:]=] [=[            def execute(item):
                normal, san = item]=] code "${code}")
string(REPLACE [=[                pair.append(y)
            u, v = pair]=] [=[                return y
            with ThreadPoolExecutor(max_workers=3) as pool:
                pair = list(pool.map(execute, programs))
            u, original, v = pair
            if (not np.array_equal(u[[0, 1, 3]], original[[0, 1, 3]])
                    or not np.array_equal(u[:, end+5:], original[:, end+5:])
                    or not np.array_equal(original[2, :end], v[2, :end])
                    or not np.array_equal(original[4], v[4])):
                raise ValueError("branch drift")]=] code "${code}")
string(REPLACE "            b, c = [y[i, window] for y in clean]" [=[            b, original_clean, c = [y[i, window] for y in clean]
            fma_score = deviation(clean[2][0], clean[2][i-1], clean[2][i], slice(end, end+50))["delta_db"]
            gain = bool(fma_score < old[k][a]["total"]["delta_db"])]=] code "${code}")
string(REPLACE "            u, v = [y[i, window] for y in mixed]" [=[            u, original_mixed, v = [y[i, window] for y in mixed]
            frozen = prior[k, a, onset]
            if (frozen["mix"] != digest(buf) or paired(u-b, x) != frozen["baseline"]
                    or paired(original_mixed-original_clean, x) != frozen["candidate"]):
                raise ValueError("315 replay drift")]=] code "${code}")
string(REPLACE "rows.append(dict(status=status," [=[rows.append(dict(status=status, gain=gain, recovery=fma_score,
                             changed=int(np.count_nonzero(original_mixed != v)),]=] code "${code}")
string(REPLACE "met=all(not r[\"beyond\"]" "met=all((r[\"status\"] == \"removed\" or r[\"gain\"]) and not r[\"beyond\"]" code "${code}")
file(WRITE "${OUT}" "${code}")
