cmake_minimum_required(VERSION 3.16)
project(f10_interval_exit C)
add_subdirectory(../quantized_exit parent EXCLUDE_FROM_ALL)
set(base "${CMAKE_CURRENT_BINARY_DIR}/parent/direction.c")
file(SHA256 "${base}" digest)
if(NOT digest STREQUAL "0ea77a1c19a5aa862bb47c56eb13e681073f5631e7d901b3d37eab116c24ba6c")
    message(FATAL_ERROR "Expected FE-F10-266 driver")
endif()
file(READ "${base}" code)
string(REPLACE [=[/* The last mic hop and the fitted lag already belong to the pending hop. */
static int quantized_echo(const stream *s, const ap_ns_state_t *ns) {
    const unsigned pos = END-HOP-s->shadow.k;
    const double ref = render_dot(ns, pos, pos, HOP);
    const double dot = mic_dot(ns, s->shadow.mic+WINDOW-HOP, pos, HOP);
    return ref > 0 && (s->mic_power - HOP*0.25)*ref <= dot*dot;
}]=] [=[/* Bounds on twice the common gain. Products can exceed signed 32 bits. */
static int quantized_echo(const stream *s, const ap_ns_state_t *ns) {
    const unsigned pos = END-HOP-s->shadow.k;
    int64_t lo = 0, hi = 0, ld = 0, hd = 0;
    for (unsigned i = 0; i < HOP; ++i) {
        int64_t d = sample_at(ns, pos+i);
        int64_t n = 2*(int64_t)s->shadow.mic[WINDOW-HOP+i];
        if (!d) {
            if (n) return 0;
            continue;
        }
        if (d < 0) { d = -d; n = -n; }
        if (!ld || (n-1)*ld > lo*d) { lo = n-1; ld = d; }
        if (!hd || (n+1)*hd < hi*d) { hi = n+1; hd = d; }
        if (lo*hd > hi*ld) return 0;
    }
    return ld != 0;
}]=] revised "${code}")
if(revised STREQUAL code)
    message(FATAL_ERROR "Missing RMS exit")
endif()
set(driver "${CMAKE_CURRENT_BINARY_DIR}/direction.c")
file(WRITE "${driver}" "${revised}")
get_target_property(sources f10_stream SOURCES)
list(REMOVE_ITEM sources "${base}")
set_property(TARGET f10_stream PROPERTY SOURCES "${driver};${sources}")
set_property(TARGET f10_stream PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
