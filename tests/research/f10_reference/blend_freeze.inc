    static ap_aec_state_t prefix, before;
    const int end = 200+n;
    ap_aec_backend_init(&state, 160, 768, 1);
    for (int arm = 0; arm < 4; ++arm) {
        blend = arm == 3;
        if (arm) state = prefix;
        for (int f = arm ? 200 : 0; f < end; ++f) {
            float mic[160], ref[160], out[160], echo[160];
            ap_aec_result_t result;
            if (f == 200 && !arm) prefix = state;
            for (int i = 0; i < 160; ++i) {
                mic[i] = input[f][i]/32768.f;
                ref[i] = arm ? 0.f : input[f][i+160]/32768.f;
            }
            ap_aec_backend_process(&state, 1, .22f, 160, mic, ref, out, echo,
                                   arm < 2, 0, &result);
        }
        before = state;
        for (int freeze = 0; freeze <= 1; ++freeze) {
            state = before;
            unsigned span = 0;
            match_tail_t tail = {0};
            for (int f = end; f < end+50; ++f) {
                float mic[160], ref[160], out[160], echo[160];
                ap_aec_result_t result;
                for (int i = 0; i < 160; ++i) {
                    mic[i] = input[f][i]/32768.f;
                    ref[i] = input[f][i+160]/32768.f;
                }
                prepare_reference(&state, &span, &tail, ref, 0);
                ap_aec_backend_process(&state, 1, freeze ? 0.f : .22f, 160,
                                       mic, ref, out, echo, 1, 0, &result);
                if (freeze && memcmp(state.weights, before.weights, sizeof(state.weights)))
                    return 4;
                if (fwrite(out, sizeof(out), 1, stdout) != 1) return 3;
            }
        }
    }
    return fflush(stdout) ? 5 : 0;
}
