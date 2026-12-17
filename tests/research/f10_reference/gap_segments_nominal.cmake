cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "0af692cec8748b811a5232f84c1774b7152a991df9443ae05aecc4fdfccee48e" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 404 evaluation and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "b98def262710a17d3b9b83159ad0534c302ddcc8d10b129f42b7d15858bf223f" "51847b014a82b003b1f142a9502479cd26f93eb8dac2ce10a5a5555778e51a74" code "${code}")
string(REPLACE "c1ea1865923c6196858179c780a2e84de0c9621d62f897242b4bbcf9ebb45a64" "63871cd616ddacfb61736320a5313a842d69fcc2445a11e30ab5188c92f15569" code "${code}")
string(REPLACE "    read(401, pin)" [=[    if read(406, pin)["selection"]["intervals"] != [[448, 462], [466, 484], [512, 518]]:
        raise ValueError("selection")
    repeat = read(404, "41de915d7730fca1315c96ae4faf2d43d6a75971ebf581464e5b5ddbc5d22d53")["rows"]]=] code "${code}")
string(REPLACE "    summary = {}" [=[    if len(repeat) != len(rows):
        raise ValueError("repeat coverage")
    for a, b in zip(repeat, rows):
        if (any(a[k] != b[k] for k in ("case", "channel", "frames", "double"))
                or any(a["schedules"][k]["double"] != v["double"] for k, v in b["schedules"].items())):
            raise ValueError("repeat drift")
    summary = {}]=] code "${code}")
if(NOT code MATCHES "repeat drift" OR NOT code MATCHES "repeat = read")
    message(FATAL_ERROR "Missing anchor")
endif()
file(WRITE "${OUT}" "${code}")
