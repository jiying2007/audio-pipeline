# Offline intervention before the first sample of the second gap.
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "821b5b86314baa83ebf07205727ae696675af3f8556fbc51294972d1adb84930"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-131 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "static ap_aec_state_t state;" "static ap_aec_state_t state, donor;" code "${code}")
string(REPLACE "00, 10, 01, 11" "00, 10, then seven interventions on 00" code "${code}")
string(REPLACE "arm < 6" "arm < 11" code "${code}")
string(REPLACE "(arm-2) & (f == 199 ? 1 : 2)" "arm == 3 && f == 199" code "${code}")
string(REPLACE "            if (!pause && arm >= 2 && state.missing)" [=[            if (f == 200 && arm == 3) donor = state;
            if (f == 200 && arm >= 4) {
                const unsigned mask = (unsigned)arm - 3;
                if (state.pos != donor.pos || state.missing != donor.missing ||
                    state.adapt_phase != donor.adapt_phase ||
                    state.steady_frames != donor.steady_frames ||
                    state.runtime_adapt_stride != donor.runtime_adapt_stride) return 5;
                if (mask & 1) memcpy(state.history, donor.history, sizeof(state.history));
                if (mask & 2) memcpy(state.weights, donor.weights, sizeof(state.weights));
                if (mask & 4) state.full_power = donor.full_power;
            }
            if (!pause && arm >= 2 && state.missing)]=] code "${code}")
if(NOT code MATCHES "mask & 4" OR NOT code MATCHES "arm == 3 && f == 199")
    message(FATAL_ERROR "State intervention missing")
endif()
file(WRITE "${OUT}" "${code}")
