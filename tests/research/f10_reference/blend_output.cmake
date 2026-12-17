# FE-F10-187. Derive a private probe without modifying the library or frozen inputs.
file(SHA256 "${INSTANCE}" sha)
if(NOT sha STREQUAL "c97665a1a587d48903c8731520b448147d2e9484843a31138ec1c060de5f4898")
    message(FATAL_ERROR "Expected the frozen ENERGY instance")
endif()
include("${CMAKE_CURRENT_LIST_DIR}/cycle_blend.cmake")
file(READ "${OUT}" body)
file(READ "${INSTANCE}" instance)
file(READ "${CMAKE_CURRENT_LIST_DIR}/blend_output.inc" correction)
string(FIND "${instance}" "void ap_aec_backend_process(" begin)
string(FIND "${instance}" "void ap_aec_backend_get_status(" end)
math(EXPR length "${end}-${begin}")
string(SUBSTRING "${instance}" ${begin} ${length} process)
string(REPLACE "void ap_aec_backend_process(" "static void correct_output(const correction_t *c, " process "${process}")
string(REPLACE "out[i] = e;" [=[out[i] = e;
        if (i+1 < c->live) {
            const float delta = ap_kernel_dot_f32(w, c->sample+i+1, taps-i-1);
            out[i] -= delta;
            echo_out[i] += delta;
        }]=] process "${process}")
string(REPLACE "echo_energy += y * y;" "echo_energy += echo_out[i]*echo_out[i];" process "${process}")
string(REPLACE "unsigned received) {" "unsigned received, correction_t *c) {" body "${body}")
string(REPLACE "unsigned *received," "unsigned *received, correction_t *c," body "${body}")
string(REPLACE "restore_period(s, ref, *received)" "restore_period(s, ref, *received, c)" body "${body}")
string(REPLACE "gain*blended_sample(cycle, ref, period, lost, i);" [=[gain*cycle[i%period];
        if (period <= 160) {
            c->sample[768-lost+i] = gain*blended_sample(cycle, ref, period, lost, i)-s->history[j];
            c->live = 768;
        }]=] body "${body}")
string(REPLACE "static int check_expiry(void) {" "static int check_expiry(void) {\n    correction_t test = {{0}, 0};\n    if (check_correction()) return 18;" body "${body}")
foreach(n 79 80 159 160)
    string(REPLACE "restore_period(&s, ref, ${n})" "restore_period(&s, ref, ${n}, &test)" body "${body}")
endforeach()
string(REPLACE "prepare_reference(&s, &received, ref," "prepare_reference(&s, &received, &test, ref," body "${body}")
string(REPLACE "unsigned span = 0;" "unsigned span = 0;\n        correction_t correction = {{0}, 0};" body "${body}")
string(REPLACE "prepare_reference(&state, &span, ref," "prepare_reference(&state, &span, &correction, ref," body "${body}")
string(REPLACE "ap_aec_backend_process(&state," "correct_output(&correction, &state," body "${body}")
string(REPLACE "if (fwrite(out," "advance_correction(&correction);\n            if (fwrite(out," body "${body}")
if(NOT process MATCHES "delta = ap_kernel_dot_f32")
    message(FATAL_ERROR "Missing correction")
endif()
file(WRITE "${OUT}" "${instance}\n${correction}\n${process}\n${body}")
