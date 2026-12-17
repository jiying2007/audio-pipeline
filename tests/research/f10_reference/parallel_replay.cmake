cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(EXISTS "${OUT}")
    message(FATAL_ERROR "Unused destination required")
endif()
file(READ "${BASE}" code)
if(sha STREQUAL "0670392b5dfd5eefb4f559041e59657ffe1987798818f48d5e73433c23988182")
    string(REPLACE "    rows, jobs, seen = [], [], {}" [=[    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(max_workers=4)
    pending = []
    rows, jobs, seen = [], [], {}]=] code "${code}")
    string(REPLACE [=[        outputs = run(arm, b"".join(job[0] for job in jobs))]=] [=[        pending.append((jobs, pool.submit(run, arm, b"".join(job[0] for job in jobs))))
        jobs = []
    pool.shutdown()
    if jobs or len(pending) != 80:
        raise ValueError("batch coverage")
    for jobs, future in pending:
        outputs = future.result()]=] code "${code}")
elseif(sha STREQUAL "8b7a91a6de40ccd9e1506261c1965bd9167a3e413aec13a50bfd5c8f153d77cf")
    string(REPLACE "        for channel in (0, 1):" [=[        from concurrent.futures import ThreadPoolExecutor
        pool = ThreadPoolExecutor(max_workers=4)
        pending = []
        for channel in (0, 1):]=] code "${code}")
    string(REPLACE [=[                a, before = trace(programs, data.tobytes(), n)
                b, after = trace(programs, changed.tobytes(), n)]=] [=[                pending.append((key, end, pool.submit(trace, programs, data.tobytes(), n),
                                pool.submit(trace, programs, changed.tobytes(), n)))
        pool.shutdown()
        if not dry_run and len(pending) != 6:
            raise ValueError("case coverage")
        for key, end, first, second in pending:
                a, before = first.result()
                b, after = second.result()]=] code "${code}")
else()
    message(FATAL_ERROR "Unknown replay")
endif()
file(WRITE "${OUT}" "${code}")
