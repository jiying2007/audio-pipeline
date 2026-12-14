file(SHA256 "${BASE}" id)
if(NOT id STREQUAL "c986d53ab5a511bcce39e98e332adab3ab069bcb35e701432302796483f04a4c")
    message(FATAL_ERROR "unexpected 136 probe")
endif()
file(READ "${BASE}" src)
string(REPLACE "static ap_aec_state_t state;" "static ap_aec_state_t state, shadow;" src "${src}")
string(REPLACE "unsigned span = 0;" "unsigned span = 0, recovering = 0;" src "${src}")
string(REPLACE "prepare_reference(&state, &span, ref, pause);" [=[
            if (arm == 2 && pause && !recovering) {
                shadow = state;
                recovering = 5;
            }
            prepare_reference(&state, &span, ref, pause);]=] src "${src}")
string(REPLACE "if (fwrite(out," [=[
            if (recovering) {
                float alternate[160], scratch[160];
                ap_aec_backend_process(&shadow, 1, .22f, 160, mic, ref,
                                       alternate, scratch, 1, 0, &result);
                if (!pause && --recovering == 0) {
                    double primary = 0, secondary = 0;
                    for (unsigned i = 0; i < 160; ++i) {
                        primary += (double)out[i]*out[i];
                        secondary += (double)alternate[i]*alternate[i];
                    }
                    if (secondary < primary)
                        memcpy(state.weights, shadow.weights, sizeof(state.weights));
                }
            }
            if (fwrite(out,]=] src "${src}")
file(WRITE "${OUT}" "${src}")
