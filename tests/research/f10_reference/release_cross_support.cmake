cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 319 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-319." "FE-F10-359. Cross-spectrum support." code "${code}")
string(REPLACE "def features(pair):" [=[def support(cross):
    amplitude = np.abs(cross)
    energy = (amplitude**2).sum(axis=-1, keepdims=True)
    value = np.divide(amplitude.sum(axis=-1, keepdims=True)**2, 12*energy,
                      out=np.zeros_like(energy), where=energy > 0)
    if not np.all(np.isfinite(value) & (value >= 0) & (value <= 1+1e-12)):
        raise ValueError("support")
    return value


def features(pair):]=] code "${code}")
string(REPLACE "c.std(axis=2, keepdims=True)" "support(cross)" code "${code}")
string(REPLACE "    x = np.random.default_rng(319)" [=[    fixture = np.zeros((3, 12), dtype=complex)
    fixture[1, 0] = 1j
    fixture[2] = 1
    for scale in (1., -2., .25j):
        if not np.array_equal(support(scale*fixture).ravel(), [0, 1/12, 1]):
            raise ValueError("support fixture")
    x = np.random.default_rng(319)]=] code "${code}")
if(NOT code MATCHES "support fixture" OR code MATCHES "c.std\\(axis=2")
    message(FATAL_ERROR "Feature substitution failed")
endif()
file(WRITE "${OUT}" "${code}")
