file(SHA256 "${BASE}" id)
if(NOT id STREQUAL "c986d53ab5a511bcce39e98e332adab3ab069bcb35e701432302796483f04a4c")
    message(FATAL_ERROR "unexpected 136 probe")
endif()
file(READ "${BASE}" src)
string(REPLACE "static ap_aec_state_t state;" "static ap_aec_state_t state, zero_boundary;" src "${src}")
string(REPLACE "prepare_reference(&state, &span, ref, pause);" [=[
            if (f == 205+n) {
                if (arm == 1) zero_boundary = state;
                if (arm == 2) {
                    const unsigned start = state.pos + AP_AEC_CAP - state.active_taps;
                    if (state.pos != zero_boundary.pos || state.active_taps != 768 ||
                        zero_boundary.active_taps != state.active_taps ||
                        memcmp(state.history+start, zero_boundary.history+start,
                               state.active_taps*sizeof(float))) return 12;
                    memcpy(state.weights, zero_boundary.weights, sizeof(state.weights));
                }
            }
            prepare_reference(&state, &span, ref, pause);]=] src "${src}")
file(WRITE "${OUT}" "${src}")
