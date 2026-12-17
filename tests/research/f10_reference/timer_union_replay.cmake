cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "e3d6b231da30e4e7e53c620283b9d6b3d26ed31a760014ee24ac8b3834c52ec0" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 364 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-364." "FE-F10-370." code "${code}")
string(REPLACE "def evaluate(probe, pin, dry_run):" [=[def evaluate(timer, probe, pin, dry_run):
    from f10_timer_stream import binaries, stream
    timers = binaries(timer)
    prior = evidence("364.results", "87607c8d1647c0f0271101d43df75a6633d9a8a5061fb3da25facc1124998a28")["development"]["rows"]
    controls_364 = {r["index"]: r for r in prior}
    anchor = evidence("369.results", "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")["development"]["rows"]
    triggers = []]=] code "${code}")
string(REPLACE "        baseline = old | pulse" [=[        baseline = old | pulse
        triggers.append(baseline)
        pulse = baseline.copy()
        row = controls_364[i]
        baseline[row["extra"]] = True]=] code "${code}")
string(REPLACE "triggers.append(baseline)" "triggers.append(baseline.copy())" code "${code}")
string(REPLACE "    if dry_run:" [=[    masks = np.stack([job[1] for job in jobs])
    actual, _ = stream(timers, masks, np.zeros_like(masks), np.stack(triggers))
    if not np.array_equal(actual, np.stack([job[2] for job in jobs])):
        raise ValueError("C timer")
    if dry_run:]=] code "${code}")
string(REPLACE "    groups = " [=[    original_results = {r["index"]: r["new"] for r in results}
    for r in anchor:
        if not r["offset"]:
            current = original_results[r["index"]]
            if any(current[k] != r["candidate"][k] for k in ("score", "hits", "error", "false")):
                raise ValueError("369 mismatch")
    groups = ]=] code "${code}")
string(REPLACE "    cli.add_argument(\"probe\"" "    cli.add_argument(\"timer\", type=Path)\n    cli.add_argument(\"probe\"" code "${code}")
file(WRITE "${OUT}" "${code}")
