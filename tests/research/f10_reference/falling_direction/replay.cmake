cmake_minimum_required(VERSION 3.16)
set(source "${CMAKE_CURRENT_LIST_DIR}/../../../../tools/codex_assets/f10_energy_adjacent.py")
file(SHA256 "${source}" digest)
if(EXISTS "${OUT}" OR NOT digest STREQUAL "ee9b7bbc91a5d3922b291e46b067ab6742ae9837f9cbe7ced8c467edf16859ff")
    message(FATAL_ERROR "Expected frozen 260 evaluator and fresh output")
endif()
file(READ "${source}" code)
string(REPLACE "FE-F10-260" "FE-F10-287" code "${code}")
string(REPLACE [=["dd24c2e6ac8d7b54c5fb76b9dccc3372a973e7fd2580ca2c5e78a980ead6246e  mdf/f10_stream\n1bf208c03ba1fedd709d07bf72000b96a65e47a48f13853362ce11c76bb0ba8d  mdfsan/f10_stream\nd1425717fee62984cc379e05fe29c932f2bfb0ae57c3b0df4cbb105665fa645c  nlms/f10_stream\n4ce493fde83e06d6c0349917128cbf860171133580f77c8443a50978c5b0cef6  nlmssan/f10_stream"]=] [=["1bb1163f6735e7dd86c7b3ecf6710b6cd1235363f062894e5e3cc6a8e054f948  mdf/f10_stream\ne510542921f6523757ddd0a0f734885cb3b191f631ce4f5d801cb03c6de1bbd7  mdfsan/f10_stream\n028c80c243186e25b9857f5706c89b756ee9de026e3612e77429a9c9ce758178  nlms/f10_stream\n1b9e018cc7d0913af4d175c58b9c276322a4f742ea5cee4286978008c8b15920  nlmssan/f10_stream"]=] revised "${code}")
if(revised STREQUAL code)
    message(FATAL_ERROR "Missing candidate identity")
endif()
string(REPLACE [=[ or np.any(pair[0]["active"] > pair[1]["active"])]=] "" traced "${revised}")
string(REPLACE "added = np.flatnonzero" [=[removed = np.flatnonzero(pair[0]["active"] > pair[1]["active"])
            echo_signal, render, _ = signals("jump")
            rms = []
            for hop in removed:
                start = int(hop-1)*160
                if start < 0:
                    raise ValueError("lag")
                lag = int(start >= 32000)
                mic = (echo_signal+target)[start:start+160]
                ref = render[start-lag:start-lag+160].astype(float)
                rms.append(np.sqrt(np.mean((mic-ref*(mic@ref)/(ref@ref))**2)))
            added = np.flatnonzero]=] traced "${traced}")
string(REPLACE "added=added," "added=added, removed=removed.tolist(), rms=rms," traced "${traced}")
string(REPLACE "return dict(met=gains" [=[prior = evidence("260.results", "a0d69bd674b9db5cc8bf4a1420f7b086efd0c61d5820c5cad41b5773a45d128e")["development"]["groups"]
    changes = []
    for g, h in zip(groups, prior):
        if (g["backend"], g["profile"]) != (h["backend"], h["profile"]):
            raise ValueError("order")
        for a, b in zip(g["rows"], h["rows"]):
            if (a["case"], a["sign"]) != (b["case"], b["sign"]):
                raise ValueError("carrier")
            changes.append([x-y for k in ("mixed", "paired") for x, y in zip(a[k], b[k])])
    removed = [x for r in rows for x in r["rms"]]
    echo_ok = all(x <= y for g, h in zip(groups, prior) for x, y in zip(g["echo"], h["echo"]))
    passed = (not removed and safe and echo_ok and all(r["after"] for r in rows)
              and not any(map(any, regressions.values())) and max(map(max, changes)) <= 0)
    return dict(met=bool(passed), removed=len(removed), above=sum(int(x > .5) for x in removed),
                changes=changes, acoustic=gains]=] traced "${traced}")
set(sparse "${CMAKE_CURRENT_LIST_DIR}/../../../../tools/codex_assets/f10_quantized_exit.py")
file(SHA256 "${sparse}" digest)
if(EXISTS "${SPARSE}" OR NOT digest STREQUAL "a987089807cc90e6a613d69f12cd96b15c7043f41f50e35912992b9cc1a69823")
    message(FATAL_ERROR "Expected frozen 266 evaluator and fresh output")
endif()
file(READ "${sparse}" original)
string(REPLACE [=["15ca20f15b12a5925ae5aa7c9345e56d6e3de206ed1dfe0ac3fa665f63dc7045  mdf/f10_stream\n07a89f1f4090ee8c574997f383a2be760e10a376c9f46e69f3a5cb818cf833be  mdfsan/f10_stream\n27514647481b4af32363b294137f11c17ccf6e74ce12b0b90dc07100ecad24cb  nlms/f10_stream\n51214c999b6c2975a8fa2117883b9a14ecd77883fb4e8cd0cd13af8ac292da9b  nlmssan/f10_stream"]=] [=["1bb1163f6735e7dd86c7b3ecf6710b6cd1235363f062894e5e3cc6a8e054f948  mdf/f10_stream\ne510542921f6523757ddd0a0f734885cb3b191f631ce4f5d801cb03c6de1bbd7  mdfsan/f10_stream\n028c80c243186e25b9857f5706c89b756ee9de026e3612e77429a9c9ce758178  nlms/f10_stream\n1b9e018cc7d0913af4d175c58b9c276322a4f742ea5cee4286978008c8b15920  nlmssan/f10_stream"]=] updated "${original}")
if(updated STREQUAL original)
    message(FATAL_ERROR "Missing probe")
endif()
string(REPLACE "FE-F10-266" "FE-F10-287" updated "${updated}")
file(WRITE "${SPARSE}" "${updated}")
file(WRITE "${OUT}" "${traced}")
