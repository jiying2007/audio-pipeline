cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 319 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-319." "FE-F10-328." code "${code}")
string(REPLACE "    return centered" [=[    indices = [0, 1, 4, 5, 8, 9, 12, 13]
    centered[:, indices] = innovation(x[:, indices])
    return centered


def innovation(x):
    state = x[0].copy()
    out = np.zeros_like(x)
    limit = np.log(2.)
    for j in range(1, len(x)):
        out[j] = x[j]-state
        state += (2./101)*np.minimum(limit, np.maximum(-limit, out[j]))
    return out]=] code "${code}")
string(REPLACE "    x = np.random.default_rng(319)" [=[    step = np.array([[0., 1.], [2., 1.], [2., 1.]])
    expected = np.array([0., 2., 2.-2.*np.log(2.)/101])
    if (not np.array_equal(innovation(step)[:, 0], expected)
            or innovation(step)[:, 1].any() or not np.array_equal(innovation(-step), -innovation(step))):
        raise ValueError("state update")
    x = np.random.default_rng(319)]=] code "${code}")
file(WRITE "${OUT}" "${code}")
