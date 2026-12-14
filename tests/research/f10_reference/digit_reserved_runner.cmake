cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_quarter_runner.cmake")
# Change only the input role and coverage checks. Keep the scoring path intact.
string(REPLACE [=[    prior = evidence("439.results", reference)["development"]["rows"]
    if not lag:
        prior = evidence("438.results", "eb5d70e4a32195a252900cbbedbe63c12b34b0ca360efe858b33a0fd89d28098")["development"]["rows"]]=]
[=[    if reference != "f1ba7d21a5739b42357f7c1e3b601ef4adc3674e71c96e81c0ad43f2834d625c":
        raise ValueError("evaluation pin")
    prior = evidence("441.results", reference)["development"][str(lag)]["rows"]]=] runner "${runner}")
string(REPLACE "audio = clips(archive)" [=[audio = clips(archive, reserved=True)
    ids = {digest for digest, _ in audio}
    if len(ids) != 20 or ids.intersection(r["sha256"] for r in prior):
        raise ValueError("role overlap")]=] runner "${runner}")
string(REPLACE [=[    if len(rows) != len(prior):
        raise ValueError("coverage")
    for row, aligned in zip(rows, prior):
        if any(row[k] != aligned[k] for k in ("index", "sha256", "k", "peak", "samples", "metrics", "stats", "active")):
            raise ValueError("view identity")]=]
[=[    expected = set(product(ids, (5, 13), (750, 3000)))
    if len(rows) != 80 or {(r["sha256"], r["k"], r["peak"]) for r in rows} != expected:
        raise ValueError("coverage")
    for row in rows:]=] runner "${runner}")
if(NOT runner MATCHES "evaluation pin" OR NOT runner MATCHES "reserved=True" OR
   NOT runner MATCHES "expected = set" OR runner MATCHES "zip\\(rows, prior")
    message(FATAL_ERROR "Unexpected evaluation source")
endif()
file(WRITE "${OUT}/reserved.py" "${runner}")
