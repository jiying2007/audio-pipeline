# FE-F10-116, independent high-band reconstruction from the first microphone.
file(SHA256 "${BASE}/follow_stream.c" c)
file(SHA256 "${BASE}/retest.py" py)
if(NOT c STREQUAL "006fe3a565feb4248f30b4cff015b478a6512fea1487d41e2e7a608a62b38156"
   OR NOT py STREQUAL "16a014a8b9d5ea78504d826000c946903641e0e6b2d247308f50e07fb39c94ee")
    message(FATAL_ERROR "Expected FE-F10-99")
endif()
file(READ "${BASE}/follow_stream.c" body)
file(READ "${BASE}/retest.py" test)
string(REPLACE "rise = current > previous+2*f->background;"
    "rise = current > previous+2*f->background && fmax(ref, upper) <= fmax(ref, prev_high);"
    body "${body}")
string(REPLACE "FE-F10-99" "FE-F10-116" test "${test}")
string(REPLACE "def expected(bits, q):"
[=[from follow_motion import WINDOW


def high_factor(payload, high):
    frames = np.frombuffer(payload, np.uint8).reshape(-1, 1281)
    x = frames[:, 1:].copy().view("=f4").reshape(-1, 2)[:, 0].astype(float)
    hops = np.lib.stride_tricks.sliding_window_view(np.pad(x, (160, 0)), 320)[::160]
    p = np.sum(abs(np.fft.rfft(hops*WINDOW)[:, 68:150])**2, axis=1)
    return np.maximum(1., np.lib.stride_tricks.sliding_window_view(p, 10).mean(1)/high)


def expected(bits, q, factor):
    if len(factor) != len(q):
        raise ValueError("factor length")]=] test "${test}")
string(REPLACE "q[i-9] > q[i-10]+2/10"
    "q[i-9] > q[i-10]+2/10 and factor[i-9] <= factor[i-10]" test "${test}")
string(REPLACE "[1.]*9+[2., last])" "[1.]*9+[2., last], [1.]*11)" test "${test}")
string(REPLACE "    prior = triple.evidence"
[=[    for last, value in ((1., 2), (2., 2), (2.01, 0)):
        if expected([4]*19+[5], [1.]*9+[2., 3.], [2.]*10+[last])[-1] != value:
            raise ValueError("high-band hold")
    prior = triple.evidence]=] test "${test}")
string(REPLACE "positions = expected(bits, q)" "positions = expected(bits, q, high_factor(payload, high))" test "${test}")
if(NOT body MATCHES "upper.*<= fmax" OR NOT test MATCHES "high-band hold" OR NOT test MATCHES "q, high_factor")
    message(FATAL_ERROR "missing hold or oracle")
endif()
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(WRITE "${OUT}/retest.py" "${test}")
