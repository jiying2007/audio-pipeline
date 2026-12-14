cmake_minimum_required(VERSION 3.16)
set(source "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_release_transfer.py")
file(SHA256 "${source}" sha)
if(EXISTS "${OUT}" OR NOT sha STREQUAL "3a4b775e377062319362d1baddb1472c78c051067bfc9e61cfc34c3318558447")
    message(FATAL_ERROR "Expected frozen 255 and fresh output")
endif()
file(READ "${source}" code)
string(REPLACE "FE-F10-255." "FE-F10-257. Past-centered." code "${code}")
string(REPLACE "    return result.reshape(-1, 16)" [=[    x = result.reshape(-1, 16)
    sums = np.vstack((np.zeros(16), x.cumsum(axis=0)))
    t = np.arange(1, len(x))
    left = np.maximum(0, t-100)
    centered = np.zeros_like(x)
    centered[t] = x[t]-(sums[t]-sums[left])/(t-left)[:, None]
    for j in (1, 99, 100, 101, len(x)-1):
        if 0 < j < len(x) and not np.allclose(
                centered[j], x[j]-x[max(0, j-100):j].mean(axis=0), rtol=0, atol=1e-11):
            raise ValueError("causal mean")
    return centered]=] code "${code}")
file(WRITE "${OUT}" "${code}")
