cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" digest)
if(NOT digest STREQUAL "79d8f27ce4695bfafd29a6ef1d22dc1e2e7392fe2d022725eff45a691312b054" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-187 and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "static void correct_output(" [=[static float projected_gain(double cross, double power) {
    if (!(power > 0 && cross > 0)) return 0.f;
    return cross >= power ? 1.f : (float)(cross/power);
}

static void correct_output(]=] code "${code}")
string(REPLACE "        out[i] = e;
        if (i+1 < c->live) {
            const float delta = ap_kernel_dot_f32(w, c->sample+i+1, taps-i-1);
            out[i] -= delta;
            echo_out[i] += delta;
        }
        echo_energy += echo_out[i]*echo_out[i];" [=[        out[i] = e;
        if (i+1 < c->live) {
            delta[i] = ap_kernel_dot_f32(w, c->sample+i+1, taps-i-1);
            cross += (double)e*delta[i];
            power += (double)delta[i]*delta[i];
        }]=] code "${code}")
string(FIND "${code}" "static void correct_output(" start)
string(SUBSTRING "${code}" 0 ${start} prefix)
string(SUBSTRING "${code}" ${start} -1 body)
string(REPLACE "    uint32_t i;
    float echo_energy" [=[    /* Fixed 160-sample research driver. Delta never enters the update. */
    float delta[160];
    double cross = 0, power = 0;
    uint32_t i;
    float echo_energy]=] body "${body}")
string(REPLACE "    result->echo_energy = echo_energy / (float)frame_samples;" [=[    const float gain = projected_gain(cross, power);
    for (i = 0; i < frame_samples; ++i) {
        if (gain > 0 && i+1 < c->live) {
            out[i] -= gain*delta[i];
            echo_out[i] += gain*delta[i];
        }
        echo_energy += echo_out[i]*echo_out[i];
    }
    result->echo_energy = echo_energy / (float)frame_samples;]=] body "${body}")
if(NOT body MATCHES "cross [+]=" OR NOT body MATCHES "gain = projected_gain")
    message(FATAL_ERROR "Missing projected correction")
endif()
file(WRITE "${OUT}" "${prefix}${body}")
