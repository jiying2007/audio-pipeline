cmake_minimum_required(VERSION 3.16)
project(f10_shared C)
option(F10_POISON "Poison the borrowed arrays before peak processing" OFF)
add_subdirectory(../ring ring EXCLUDE_FROM_ALL)
get_filename_component(base ".." ABSOLUTE)
set(header "${base}/../../../src/enhance/ap_enhance.h")
set(probe "${base}/stream/stream.c")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${header}" "${probe}")
file(SHA256 "${header}" h)
file(SHA256 "${probe}" p)
if(NOT h STREQUAL "22e3760204b05c04fbbda3f4fa1df79ccd127dad276c4b10ba3e9ebe1ee55cdf" OR
   NOT p STREQUAL "880b45b388e15efc3784ce6f6dc5c5191f29e6cb62287051ea3e9359a6d1bb00")
    message(FATAL_ERROR "F10-59 requires the reviewed NS and stream layouts")
endif()

# Keep the history by value. Pass the owner's scratch explicitly for this call.
file(READ "${header}" types)
string(FIND "${types}" "typedef struct ap_ns_state {" begin)
string(FIND "${types}" "} ap_ns_state_t;" end)
math(EXPR length "${end}-${begin}")
string(SUBSTRING "${types}" ${begin} ${length} fields)
string(REPLACE "struct ap_ns_state" "struct peak_history" fields "${fields}")
string(REPLACE "ap_complex_t spectrum[AP_NS_FFT_MAX];" "" fields "${fields}")
string(REPLACE "float echo_power[AP_NS_BINS_MAX];" "" fields "${fields}")

file(READ "${CMAKE_CURRENT_BINARY_DIR}/ring/stream/branch.inc" branch)
string(REPLACE "ap_ns_state_t *s" "peak_history *s" branch "${branch}")
string(REPLACE "ap_ns_process(peak_history *s," "ap_ns_process(peak_history *s, ap_ns_state_t *scratch," branch "${branch}")
string(REPLACE "s->spectrum" "scratch->spectrum" branch "${branch}")
string(REPLACE "s->echo_power" "scratch->echo_power" branch "${branch}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/branch.inc" "${branch}")

file(READ "${probe}" stream)
string(REPLACE "../rolling_path.c" "${base}/rolling_path.c" stream "${stream}")
string(REPLACE "typedef struct {\n    ap_ns_state_t ns;"
    "${fields}} peak_history;
_Static_assert(sizeof(peak_history) + sizeof(((ap_ns_state_t*)0)->spectrum)
               + sizeof(((ap_ns_state_t*)0)->echo_power) == sizeof(ap_ns_state_t),
               \"unexpected NS layout\");
typedef struct {
    peak_history ns;" stream "${stream}")
string(REPLACE "peak_process(&s->branch.ns,"
    "#ifdef F10_POISON
    for (unsigned i=0; i<AP_NS_FFT_MAX; ++i)
        p->ns.spectrum[i].re = p->ns.spectrum[i].im = NAN;
    for (unsigned i=0; i<AP_NS_BINS_MAX; ++i) p->ns.echo_power[i] = NAN;
#endif
    peak_process(&s->branch.ns, &p->ns," stream "${stream}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/shared.c" "${stream}")

get_target_property(sources f10_stream SOURCES)
list(REMOVE_ITEM sources stream.c)
set_property(TARGET f10_stream PROPERTY SOURCES "${CMAKE_CURRENT_BINARY_DIR}/shared.c;${sources}")
set_property(TARGET f10_stream PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
if(F10_POISON)
    target_compile_definitions(f10_stream PRIVATE F10_POISON)
endif()
