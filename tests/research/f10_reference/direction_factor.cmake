cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "d855cafd63b452badb36acbf5b4709f2da6c6cf832627ac7f5c296a39cc88e43" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-225 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "static int pass," "static float raw_error[160], direction[160];\nstatic int pass," code "${code}")
string(REPLACE "observed = gain;" [=[observed = gain;
    for (i = 0; i < frame_samples; ++i) {
        raw_error[i] = out[i];
        direction[i] = i+1 < c->live ? delta[i] : 0.f;
    }]=] code "${code}")
string(REPLACE "if (fwrite(out," [=[if (fwrite(raw_error, sizeof(raw_error), 1, stdout) != 1 ||
                fwrite(direction, sizeof(direction), 1, stdout) != 1) return 3;
            if (fwrite(out,]=] code "${code}")
if(NOT code MATCHES "fwrite[(]direction")
    message(FATAL_ERROR "Missing direction")
endif()
file(WRITE "${OUT}" "${code}")
