cmake_minimum_required(VERSION 3.16)
set(base "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_release_replay.py")
file(SHA256 "${base}" sha)
if(NOT sha STREQUAL "f81a387f5713805fc444de38cded8b68b9e6989e7a7be69bc932777ae05bef00" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen replay and unused destination")
endif()
file(READ "${base}" code)
string(REPLACE "FE-F10-258." "FE-F10-320." code "${code}")
string(REPLACE "center257" "coherence319" code "${code}")
string(REPLACE "e258a7c0522fccb3680dea4f2debea6e83735ccf14a5e4772fed480cf583d1d1" "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec" code "${code}")
string(REPLACE "257.results" "319.results" code "${code}")
string(REPLACE "149f1af168aa3ad3357b3be6234a2521e811f3f27641720355a2c9463cffd794" "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d" code "${code}")
string(REPLACE "    return dict(met=met, summary=summary, rows=rows)" [=[    hard = [r["index"] for r in prior["hard"]]
    by_hash = {inputs[r["index"]]["sha256"]: r for r in rows}
    subset = [by_hash[inputs[i]["sha256"]] for i in hard]
    unique = {r["index"]: r for r in subset}
    if len(hard) != 21 or len(set(hard)) != 21 or len(unique) != 18 or len(by_hash) != 640:
        raise ValueError("hard coverage")
    return dict(met=met, summary=summary, rows=rows,
                hard_indices=hard, hard_map=[r["index"] for r in subset],
                unique_changed=sum(r["changed"] for r in unique.values()),
                hard_changed=sum(r["changed"] for r in subset))]=] code "${code}")
file(WRITE "${OUT}" "${code}")
