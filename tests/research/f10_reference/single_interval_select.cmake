cmake_minimum_required(VERSION 3.16)
set(source "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_interval_screen.py")
file(SHA256 "${source}" sha)
file(SHA256 "${BASE}" driver)
if(NOT sha STREQUAL "edd694995e651d82c6c4487be3b5808d1284b9601a77cabaf7259e06cef6d868" OR
   NOT driver STREQUAL "011696512d0604edfd7f825ac88c300fa1ffe289da0e51b15f34763f2c676821" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 340 and unused destination")
endif()
file(READ "${BASE}" code)
file(READ "${source}" screen)
string(REPLACE "    passed = 0" "    passed = 0\n    choices = {}" screen "${screen}")
string(REPLACE "        passed += int(all(checks))" [=[        passed += int(all(checks))
        if all(checks):
            l, h = int(lo[i]), int(hi[i])
            grid = max(1 << b for b in range(9) if l % (1 << b) == h % (1 << b) == 0)
            gains = [v["record"]["baseline"]-evaluate(v, mask)[0] for v in views]
            choices[l, h] = (grid, min(gains), h-l, -l)]=] screen "${screen}")
string(REPLACE "    return dict(met=bool(passed)" "    summary = dict(met=bool(passed)" screen "${screen}")
string(APPEND screen [=[
    expected = read(340, "93aa45ef8e9ee4f571556182c69eac1eb15bfc0d264f7784d98122524e01f341")
    if json.loads(json.dumps(summary)) != expected or len(choices) != passed:
        raise ValueError("340 drift")
    l, h = max(choices, key=choices.get)
    neighbors = sum((l+i, h+j) in choices for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j)
    return dict(**summary, start=l, stop=h, rank=choices[l, h], neighbors=neighbors)
]=])
string(REPLACE "    from f10_interval_screen import screen" "" code "${code}")
string(REPLACE "if __name__" "${screen}\nif __name__" code "${code}")
file(WRITE "${OUT}" "${code}")
