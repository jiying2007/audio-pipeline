cmake_minimum_required(VERSION 3.16)
project(f10_ring C)
add_subdirectory(../stream stream EXCLUDE_FROM_ALL)
# Avoid pulling the unmodified pipeline definitions into the probe with the DSP objects.
set_property(TARGET audio_pipeline PROPERTY UNITY_BUILD OFF)
get_filename_component(src "../../../../src" ABSOLUTE)
set(gen "${CMAKE_CURRENT_BINARY_DIR}/private")
foreach(ext c h)
    set(path "${src}/sync/ap_sync.${ext}")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
    file(SHA256 "${path}" sha)
    if((ext STREQUAL "c" AND NOT sha STREQUAL "6580e9c482d01020f82acfb83dce37eeb7254cd25936a6a72d1da9a8739de6c1") OR
       (ext STREQUAL "h" AND NOT sha STREQUAL "e855c8a517d7030be90ca4190cad75e84f8764fc35cebef9032cc001b7b47630"))
        message(FATAL_ERROR "Unreviewed sync inputs")
    endif()
    file(READ "${path}" ${ext})
endforeach()
set(prefix "")
foreach(name init reset push_render get_reference track_delay observe_timestamps note_capture get_status)
    string(APPEND prefix "#define ap_sync_${name} ring_sync_${name}\n")
endforeach()
string(REPLACE "#define AP_RENDER_CAP AP_BUILD_RENDER_CAP"
    "#ifdef F10_MISSING_GUARD\n#define F10_GUARD 0u\n#else\n#define F10_GUARD 1u\n#endif
#define AP_RENDER_CAP (AP_BUILD_MAX_DELAY_MS * AP_BUILD_MAX_INTERNAL_RATE_HZ / 1000u + AP_BUILD_INTERNAL_FRAME_MAX + F10_GUARD)" h "${h}")
string(REPLACE "uint64_t render_total;" "uint32_t next;\n    uint64_t render_total;" h "${h}")
string(REPLACE "s->render_ring[s->render_total & (AP_RENDER_CAP - 1u)] = render[i];"
    "s->render_ring[s->next] = render[i];\n        if (++s->next == AP_RENDER_CAP) s->next = 0u;" c "${c}")
string(REPLACE "return s->render_ring[(uint64_t)index & (AP_RENDER_CAP - 1u)];"
    "const uint32_t age = (uint32_t)(s->render_total - (uint64_t)index);
    const uint32_t pos = s->next >= age ? s->next - age : s->next + AP_RENDER_CAP - age;
    return s->render_ring[pos];" c "${c}")
file(WRITE "${gen}/sync/ap_sync.h" "${prefix}${h}")
file(WRITE "${gen}/ring.c" "${c}")

# Recompile both consumers of the private pipeline layout in the executable.
# The library and its independently callable module keep the original layout.
target_sources(f10_stream PRIVATE "${src}/core/ap_pipeline.c" "${src}/core/ap_pipeline_query.c")
set_target_properties(f10_stream PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
foreach(test baseline compact missing)
    add_executable(${test} compare.c)
    target_include_directories(${test} PRIVATE "${src}")
    target_link_libraries(${test} PRIVATE audio_pipeline)
    target_compile_options(${test} PRIVATE -Wall -Wextra -Werror)
endforeach()
target_compile_definitions(missing PRIVATE F10_MISSING_GUARD)
foreach(target f10_stream compact missing)
    target_sources(${target} PRIVATE "${gen}/ring.c")
    target_include_directories(${target} BEFORE PRIVATE "${gen}")
endforeach()
add_custom_target(f10_ring DEPENDS f10_stream baseline compact missing)
