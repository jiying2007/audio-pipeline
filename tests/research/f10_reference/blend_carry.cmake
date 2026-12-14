# FE-F10-183. Offline state interventions only.
include("${CMAKE_CURRENT_LIST_DIR}/blend_factorial.cmake")
file(READ "${OUT}" code)
string(REPLACE "static ap_aec_state_t state;" "static ap_aec_state_t state, donor;\nstatic unsigned donor_span;" code "${code}")
string(REPLACE "00, 10, 01, 11" "00, 10, seven interventions on 00" code "${code}")
string(REPLACE "arm < 6" "arm < 11" code "${code}")
string(REPLACE "enable_blend = arm >= 2 && ((arm-2) & (f == 199 ? 1 : 2));" [=[enable_blend = arm == 3 && f == 199;
            if (f == 200 && arm == 3) {
                donor = state;
                donor_span = span;
            }
            if (f == 200 && arm >= 4) {
                const unsigned mask = (unsigned)arm-3;
                if (span != donor_span || state.pos != donor.pos ||
                    state.missing != donor.missing || state.adapt_phase != donor.adapt_phase ||
                    state.steady_frames != donor.steady_frames ||
                    state.runtime_adapt_stride != donor.runtime_adapt_stride) return 5;
                if (mask & 1) memcpy(state.history, donor.history, sizeof(state.history));
                if (mask & 2) memcpy(state.weights, donor.weights, sizeof(state.weights));
                if (mask & 4) state.full_power = donor.full_power;
            }]=] code "${code}")
if(NOT code MATCHES "mask & 4" OR NOT code MATCHES "arm < 11")
    message(FATAL_ERROR "Missing transfer arms")
endif()
file(WRITE "${OUT}" "${code}")
