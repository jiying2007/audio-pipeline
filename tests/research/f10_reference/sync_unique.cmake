option(F10_UNIQUE_TRACE "Private SYNC-12-U route candidate" OFF)
if(F10_UNIQUE_TRACE)
    set(path "${root}/src/sync/ap_sync.c")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
    file(SHA256 "${path}" identity)
    if(NOT identity STREQUAL "6580e9c482d01020f82acfb83dce37eeb7254cd25936a6a72d1da9a8739de6c1")
        message(FATAL_ERROR "SYNC-12-U source changed")
    endif()
    # Resolve the private object before extracting members of the static library.
    set_target_properties(audio_pipeline PROPERTIES UNITY_BUILD OFF)
    file(READ "${path}" source)
    set(anchor "if (raw_jump > sample_rate_hz / 50u) {")
    string(REPLACE "${anchor}" "${anchor}
            if (!ap_sync_peak_is_unique(coarse_peaks, coarse_peak_count,
                                        best_delay, best, coarse_step)) {
                s->route_candidate_confirmations = 0u;
                event->delay_observed = 0u;
                return;
            }" candidate "${source}")
    if(candidate STREQUAL source)
        message(FATAL_ERROR "Missing SYNC-12-U anchor")
    endif()
    set(private_src "${CMAKE_CURRENT_BINARY_DIR}/sync_unique.c")
    file(WRITE "${private_src}" "${candidate}")
    set(confirm_anchor "best_delay = s->route_candidate_delay;")
    string(REPLACE "${confirm_anchor}" "${confirm_anchor}
            if (ap_sync_delay_score(s, mic, frame_samples, best_delay, 1u) < 0.5f) {
                event->delay_observed = 0u;
                return;
            }" confirmed "${source}")
    if(confirmed STREQUAL source)
        message(FATAL_ERROR "Missing SYNC-12-C anchor")
    endif()
    set(confirm_src "${CMAKE_CURRENT_BINARY_DIR}/sync_confirm.c")
    file(WRITE "${confirm_src}" "${confirmed}")
    add_executable(f10_confirm sync_bench.c "${confirm_src}")
    add_executable(f10_confirm_drift "${root}/tests/test_drift_res.c" "${confirm_src}")
    add_executable(f10_confirm_time "${root}/tests/test_sync_observation_time.c" "${confirm_src}")
    target_compile_definitions(f10_confirm_time PRIVATE AP_SYNC_TEST_INTERNAL_COUNTERS=1)
    add_executable(f10_change sync_change.c)
    add_executable(f10_confirm_change sync_change.c "${confirm_src}")
    set(coherent_src "${CMAKE_CURRENT_BINARY_DIR}/sync_coherent.c")
    set(call "ap_sync_confirm_route_candidate(s, best_delay, coarse_step)")
    string(REPLACE "${call}" "f10_confirm(s, mic, frame_samples, best_delay, coarse_step)"
           coherent "${source}")
    if(coherent STREQUAL source)
        message(FATAL_ERROR "Missing SYNC-13 anchor")
    endif()
    set(decl "static int f10_confirm(ap_sync_state_t *, const float *, uint32_t, uint32_t, uint32_t);")
    file(WRITE "${coherent_src}" "#include <math.h>\n#include \"sync/ap_sync.h\"\n${decl}\n${coherent}\n#include \"coherent.inc\"\n")
    add_executable(f10_coherent sync_bench.c "${coherent_src}")
    add_executable(f10_coherent_change sync_change.c "${coherent_src}")
    add_executable(f10_coherent_drift "${root}/tests/test_drift_res.c" "${coherent_src}")
    add_executable(f10_coherent_time "${root}/tests/test_sync_observation_time.c" "${coherent_src}")
    target_compile_definitions(f10_coherent_time PRIVATE AP_SYNC_TEST_INTERNAL_COUNTERS=1)
    add_executable(f10_unique sync_bench.c "${private_src}")
    add_executable(f10_unique_drift "${root}/tests/test_drift_res.c" "${private_src}")
    add_executable(f10_unique_time "${root}/tests/test_sync_observation_time.c" "${private_src}")
    target_compile_definitions(f10_unique_time PRIVATE AP_SYNC_TEST_INTERNAL_COUNTERS=1)
    foreach(t f10_unique f10_unique_drift f10_unique_time f10_confirm f10_confirm_drift
              f10_confirm_time f10_change f10_confirm_change
              f10_coherent f10_coherent_change f10_coherent_drift f10_coherent_time)
        target_compile_features(${t} PRIVATE c_std_11)
        target_compile_options(${t} PRIVATE -UNDEBUG -Wall -Wextra -Werror)
        target_compile_definitions(${t} PRIVATE $<TARGET_PROPERTY:audio_pipeline,COMPILE_DEFINITIONS>)
        target_include_directories(${t} PRIVATE "${root}/src" "${CMAKE_CURRENT_LIST_DIR}")
        target_link_libraries(${t} PRIVATE audio_pipeline)
    endforeach()
endif()
