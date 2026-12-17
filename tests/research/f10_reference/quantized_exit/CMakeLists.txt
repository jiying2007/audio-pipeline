cmake_minimum_required(VERSION 3.16)
project(f10_quantized_exit C)
add_subdirectory(../energy_adjacent parent EXCLUDE_FROM_ALL)
set(base "${CMAKE_CURRENT_BINARY_DIR}/parent/direction.c")
file(SHA256 "${base}" digest)
if(NOT digest STREQUAL "61512aa42114dbcb424a7d3bf5fe7dae764346e9e7378075fc3db84c41231944")
    message(FATAL_ERROR "Expected FE-F10-260 driver")
endif()
file(READ "${base}" code)
string(REPLACE "int stream_step(" [=[
/* The last mic hop and the fitted lag already belong to the pending hop. */
static int quantized_echo(const stream *s, const ap_ns_state_t *ns) {
    const unsigned pos = END-HOP-s->shadow.k;
    const double ref = render_dot(ns, pos, pos, HOP);
    const double dot = mic_dot(ns, s->shadow.mic+WINDOW-HOP, pos, HOP);
    return ref > 0 && (s->mic_power - HOP*0.25)*ref <= dot*dot;
}

int stream_step(]=] body "${code}")
string(REPLACE "|| adjacent)" "|| (adjacent && !quantized_echo(s, &p->ns)))" revised "${body}")
if(revised STREQUAL body OR body STREQUAL code)
    message(FATAL_ERROR "Missing adjacent gate or step")
endif()
set(driver "${CMAKE_CURRENT_BINARY_DIR}/direction.c")
file(WRITE "${driver}" "${revised}")
get_target_property(sources f10_stream SOURCES)
list(REMOVE_ITEM sources "${base}")
set_property(TARGET f10_stream PROPERTY SOURCES "${driver};${sources}")
set_property(TARGET f10_stream PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
