cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "6f3e1af744b700359b330d12f9f22a2372dd455bcc2de100c7a7c5b1b5ff2e09" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected long history bound and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-323." "FE-F10-324." code "${code}")
string(REPLACE "choices=(30, 50, 100)" "choices=(100,)" code "${code}")
string(FIND "${code}" "    rows = []" start)
string(FIND "${code}" "if __name__" end)
if(start LESS 0 OR end LESS start)
    message(FATAL_ERROR "Missing evaluation body")
endif()
string(SUBSTRING "${code}" 0 ${start} prefix)
string(SUBSTRING "${code}" ${end} -1 suffix)
file(WRITE "${OUT}" "${prefix}" [=[    rows, unique = [], {}
    for i, local, post, active, z, ref, steps in trials:
        key = inputs[i]["sha256"]
        bank = np.concatenate([t[1] for t in trials if inputs[t[0]]["sha256"] != key])
        if admissible(local, all_voice).any():
            raise ValueError("self coverage")
        errors = np.flatnonzero(admissible(local, bank)).tolist()
        result = dict(voice=len(local), held_errors=errors, bank=len(bank))
        if not errors:
            allow = active & admissible(post, bank)
            db = assess(z, ref, steps*allow[:, None])[1]
            result.update(full_db=db, timely=bool(allow[:20].any()))
        if unique.setdefault(key, result) != result:
            raise ValueError("alias drift")
        rows.append(dict(index=i, **result))
    if len(unique) != 18:
        raise ValueError("audio coverage")
    failures = sum(bool(r["held_errors"]) for r in unique.values())
    return dict(met=not failures and all(r["timely"] and r["full_db"] >= 3 for r in unique.values()),
                failed_inputs=failures, failed_views=sum(bool(r["held_errors"]) for r in rows),
                error_hops=sum(len(r["held_errors"]) for r in unique.values()),
                total_hops=sum(r["voice"] for r in unique.values()), rows=rows)


]=] "${suffix}")
