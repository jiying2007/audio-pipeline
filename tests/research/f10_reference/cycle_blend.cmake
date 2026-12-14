# FE-F10-181. Use a full cycle of the first received frame when available.
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "c986d53ab5a511bcce39e98e332adab3ab069bcb35e701432302796483f04a4c" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected original cycle probe and fresh output")
endif()
file(READ "${BASE}" body)
string(REPLACE "static int restore_period(" [=[static float blended_sample(const float *cycle, const float *ref,
                            unsigned lag, unsigned lost, unsigned i) {
    const float past = cycle[i%lag];
    if (lag > 160) return past;
    const unsigned phase = (lag - (lost-i)%lag)%lag;
    const float alpha = (float)(i+1)/(float)(lost+1);
    return past + alpha*(ref[phase]-past);
}

static int restore_period(]=] body "${body}")
string(REPLACE "gain*cycle[i%period]" "gain*blended_sample(cycle, ref, period, lost, i)" body "${body}")
string(REPLACE "ap_aec_state_t s = {0};" [=[float ramp[160], blank[161] = {0};
    for (unsigned i = 0; i < 160; ++i) ramp[i] = (float)(i+1);
    if (blended_sample(blank, ramp, 160, 160, 0) != 1.f/161.f ||
        blended_sample(blank, ramp, 88, 320, 0) != (1.f/321.f)*33.f ||
        blended_sample(blank, ramp, 88, 320, 319) != (320.f/321.f)*88.f ||
        blended_sample(blank, NULL, 161, 320, 160) != 0.f) return 12;
    ap_aec_state_t s = {0};]=] body "${body}")
if(NOT body MATCHES "gain[*]blended_sample" OR NOT body MATCHES "return 12;")
    message(FATAL_ERROR "Missing blend or boundary test")
endif()
file(WRITE "${OUT}" "#include <stddef.h>\n${body}")
