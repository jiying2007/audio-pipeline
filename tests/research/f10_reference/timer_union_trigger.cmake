cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "7d53232d43318f21129d66338a79327ec2a737bde5969ce134b04b1b082517c9" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 368 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-368." "FE-F10-369." code "${code}")
string(REPLACE "    setup = setups([])" [=[    setup = setups([])
    prior = evidence("368.results", "4341ed05870b2bde5cb8fa1a5d1780ff8f0f7f78cd2741ba6779ca0c3989eb5d")["development"]["rows"]
    indexed = {(r["index"], r["offset"]): r for r in prior}]=] code "${code}")
string(REPLACE "        return row" [=[        if indexed[i, offset] != row:
            raise ValueError("368 replay")
        active, signature = stream(timers, mask[None], np.zeros_like(old)[None], (old | new)[None])
        candidate = active[0]
        if np.any(extended & ~candidate):
            raise ValueError("lost action")
        changed = candidate & ~extended
        affected = changed | np.r_[False, changed[:-1]]
        test = waveform(arms[1], quiet, cal, pair, candidate)
        if not np.array_equal(test[:, 160], mask) or test[~affected].tobytes() != y[~affected].tobytes():
            raise ValueError("synthesis")
        result = measure(test, pair, noise, start, voice)
        result["delta"] = float(result["delta"])
        row["origins"] = [[int(t-post[0]), bool(old[t]), bool(new[t])] for t in post if union[t]]
        row["candidate"] = dict(score=result, timer=signature, all_pass=all(passed(result)),
                                error=int(candidate[speech].sum()), false=bool((old | new | candidate)[speech].any()),
                                hit=bool(candidate[post[:20]].any()), hits=np.flatnonzero(candidate[post]).tolist(),
                                added=np.flatnonzero(changed).tolist())
        return row]=] code "${code}")
string(REPLACE [=[r["new"]["all_pass"] and not r["new"]["false"] and r["new"]["timely"]]=]
    [=[r["candidate"]["all_pass"] and not r["candidate"]["false"] and r["candidate"]["hit"]]=] code "${code}")
if(NOT code MATCHES "368 replay" OR NOT code MATCHES "candidate.*all_pass")
    message(FATAL_ERROR "Substitution")
endif()
file(WRITE "${OUT}" "${code}")
