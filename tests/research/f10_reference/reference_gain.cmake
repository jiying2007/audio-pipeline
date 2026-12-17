cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "30826f84d8512ad5137fdcc14b9ef2c501cd159e9ff3928ed82dbde95dca5241" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-227 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "float snapshot[768];" "float snapshot[768];\n    float confidence;" code "${code}")
string(REPLACE "static int restore_period(" [=[static float agreement(const float *cycle, unsigned period, unsigned lost,
                       const float *ref) {
    double cross = 0, power = 0;
    for (unsigned i = 0; i < 160; ++i) {
        const double p = cycle[(lost+i)%period], r = ref[i];
        cross += p*r;
        power += p*p + r*r;
    }
    return projected_gain(2*cross, power);
}

static int restore_period(]=] code "${code}")
string(REPLACE "    if (period <= 160)
        memcpy(c->snapshot, s->weights, sizeof(c->snapshot));" [=[    if (period <= 160) {
        memcpy(c->snapshot, s->weights, sizeof(c->snapshot));
        c->confidence = agreement(cycle, period, lost, ref);
    }]=] code "${code}")
string(REPLACE "    float delta[160];
    double cross = 0, power = 0;" "" code "${code}")
string(REPLACE "        if (i+1 < c->live) {
            delta[i] = ap_kernel_dot_f32(c->snapshot, c->sample+i+1, taps-i-1);
            cross += (double)e*delta[i];
            power += (double)delta[i]*delta[i];
        }" [=[        if (i+1 < c->live && c->confidence > 0) {
            const float delta = ap_kernel_dot_f32(c->snapshot, c->sample+i+1, taps-i-1);
            out[i] -= c->confidence*delta;
            echo_out[i] += c->confidence*delta;
        }
        echo_energy += echo_out[i]*echo_out[i];]=] code "${code}")
string(FIND "${code}" "    const float gain = projected_gain(cross, power);" first)
string(FIND "${code}" "    result->echo_energy = echo_energy / (float)frame_samples;" last REVERSE)
if(first LESS 1 OR last LESS_EQUAL first OR NOT code MATCHES "confidence = agreement")
    message(FATAL_ERROR "Projection site drift")
endif()
string(SUBSTRING "${code}" 0 ${first} a)
string(SUBSTRING "${code}" ${last} -1 b)
file(WRITE "${OUT}" "${a}${b}")
