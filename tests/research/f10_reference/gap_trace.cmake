option(F10_GAP_TRACE "Observe adaptation in a private copy of the gap probe" OFF)
if(F10_GAP_TRACE)
    get_target_property(sources audio_pipeline SOURCES)
    get_target_property(base audio_pipeline SOURCE_DIR)
    set(trace_sources)
    foreach(src IN LISTS sources)
        get_filename_component(path "${src}" ABSOLUTE BASE_DIR "${base}")
        if(path MATCHES "/src/aec/ap_aec_(nlms|mdf).c$")
            set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
            file(SHA256 "${path}" actual)
            if(actual STREQUAL "b98a9f9b1ff0bd5c2ddb87dde650a7c426a3331eb26c29c6e3057a067c887b48")
                set(anchor "if (do_adapt) ap_mdf_adapt(state, error, mu);")
                set(replacement "if (do_adapt) { ++f10_updates; ap_mdf_adapt(state, error, mu); }")
            elseif(actual STREQUAL "fd9b3f84163481ef729a68ecd8e5b214a6de494f977350edf2e6d9d81cd9c87e")
                set(anchor "ap_kernel_nlms_update(w, hist, step, taps);")
                set(replacement "++f10_updates; ${anchor}")
            else()
                message(FATAL_ERROR "GAP-06 backend changed")
            endif()
            file(READ "${path}" original)
            string(REPLACE "${anchor}" "${replacement}" instrumented "${original}")
            set(end_marker "result->echo_energy = echo_energy / (float)frame_samples;")
            string(REPLACE "${end_marker}" "${end_marker} f10_note(state, result->echo_energy);"
                   traced "${instrumented}")
            if(original STREQUAL instrumented OR traced STREQUAL instrumented)
                message(FATAL_ERROR "Missing GAP-06 probe point")
            endif()
            set(path "${CMAKE_CURRENT_BINARY_DIR}/f10_backend.c")
            set(observer "#include \"aec/ap_aec.h\"\nextern unsigned f10_updates;\nvoid f10_note(const ap_aec_state_t *, float);\n")
            file(WRITE "${path}" "${observer}${traced}")
            # In this experiment only, the sole far=0 interval is a known
            # artificial gap. Hold the scheduler input while blocking updates.
            string(REPLACE "ap_aec_update_runtime_stride(state, far_end_active, double_talk_active);"
                           "ap_aec_update_runtime_stride(state, 1, double_talk_active);"
                           cadence "${traced}")
            if(cadence STREQUAL traced)
                message(FATAL_ERROR "CADENCE-07 scheduler call missing")
            endif()
            file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/f10_cadence.c" "${observer}${cadence}")
        endif()
        list(APPEND trace_sources "${path}")
    endforeach()
    list(REMOVE_ITEM trace_sources "${CMAKE_CURRENT_BINARY_DIR}/f10_backend.c")
    add_executable(f10_trace_state gap.c trace_state.c ${trace_sources} "${CMAKE_CURRENT_BINARY_DIR}/f10_backend.c")
    add_executable(f10_cadence gap.c trace_state.c ${trace_sources} "${CMAKE_CURRENT_BINARY_DIR}/f10_cadence.c")
    set(probes f10_trace_state f10_cadence)
    if(AP_AEC_BACKEND STREQUAL "NLMS")
        # One fresh instance per process. Only an injected gap has far=0.
        set(update "++f10_updates; ap_kernel_nlms_update(w, hist, step, taps);")
        string(REPLACE "const float x = ref[i];"
               "const float x = ref[i]; static uint32_t missing; if (!far_end_active) missing = taps; else if (missing) --missing;"
               tracked "${cadence}")
        string(REPLACE "${update}" "if (!missing) { ${update} }" guarded "${tracked}")
        if(tracked STREQUAL cadence OR guarded STREQUAL tracked)
            message(FATAL_ERROR "Missing HISTORY-09 anchor")
        endif()
        file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/f10_history.c" "${observer}${guarded}")
        add_executable(f10_history gap.c trace_state.c ${trace_sources} "${CMAKE_CURRENT_BINARY_DIR}/f10_history.c")
        list(APPEND probes f10_history)
        # Single-stream experiments with a fresh process for every input.
        set(gate "if (far_end_active && !double_talk_active) {\n            state->adapt_phase++;")
        string(REPLACE "${gate}"
               "if (!double_talk_active) {\n            state->adapt_phase++;"
               partial "${cadence}")
        string(REPLACE "${update}"
               "if (missing < taps) { ++f10_updates; ap_kernel_nlms_update(w, hist, step * ((float)(taps - missing) / (float)taps), taps); }"
               scaled "${partial}")
        string(REPLACE "const float x = ref[i];"
               "const float x = ref[i]; static uint32_t missing; if (far_end_active) missing = 0; else if (missing < taps) ++missing;"
               weighted "${scaled}")
        string(REPLACE "const float step = mu * e / norm;"
               "static float last_norm; if (!missing) last_norm = norm; const float step = mu * e / (missing && norm < last_norm ? last_norm : norm);"
               limited "${tracked}")
        if(partial STREQUAL cadence OR scaled STREQUAL partial OR weighted STREQUAL scaled OR limited STREQUAL tracked)
            message(FATAL_ERROR "Missing PARTIAL-10 or NORM-10 anchor")
        endif()
        set(fraction "((float)(taps - missing) / (float)taps)")
        string(REPLACE "step * ${fraction}" "step * ${fraction} * ${fraction}" paired "${weighted}")
        if(paired STREQUAL weighted)
            message(FATAL_ERROR "Missing GAP-11 anchor")
        endif()
        # FE-F10-15-E. Only one injected gap, with a fresh process per case.
        string(REPLACE "const float step = mu * e / norm;"
               "static float full_power; if (!missing) full_power = norm - 1.0e-6f; const float step = mu * e / (norm + full_power * ((float)missing / (float)taps));"
               energy "${weighted}")
        if(energy STREQUAL weighted)
            message(FATAL_ERROR "Missing FE-F10-15-E normalization anchor")
        endif()
        # GAP-26-R: age one injected gap out of the actual tap window.
        set(age_gap [=[
            static uint32_t lost, recovered;
            if (!far_end_active) {
                if (lost < taps) ++lost;
                recovered = 0;
            } else if (lost && ++recovered >= taps) {
                lost = 0;
            }
            const uint32_t absent = lost < taps-recovered ? lost : taps-recovered;
        ]=])
        string(REPLACE "const float x = ref[i];" "const float x = ref[i]; ${age_gap}"
               aging "${energy}")
        string(REPLACE "if (!missing) full_power" "if (!absent) full_power" held "${aging}")
        string(REPLACE "full_power * ((float)missing" "full_power * ((float)absent"
               recover "${held}")
        if(aging STREQUAL energy OR held STREQUAL aging OR recover STREQUAL held)
            message(FATAL_ERROR "Missing GAP-26-R recovery anchor")
        endif()
        string(REPLACE "full_power * ((float)absent"
               "(missing ? full_power : (full_power > norm-1.0e-6f ? full_power-(norm-1.0e-6f) : 0.0f)) * ((float)absent"
               deficit "${recover}")
        if(deficit STREQUAL recover)
            message(FATAL_ERROR "Missing GAP-26-D recovery anchor")
        endif()
        string(REPLACE "full_power-(norm-1.0e-6f)"
               "(full_power > 2.0f*(norm-1.0e-6f) ? norm-1.0e-6f : full_power-(norm-1.0e-6f))"
               bounded "${deficit}")
        if(bounded STREQUAL deficit)
            message(FATAL_ERROR "Missing GAP-26-B recovery anchor")
        endif()
        # GAP-27-P uses only the received frame and the explicit gap length.
        set(backfill [=[
            static uint32_t missing;
            if (far_end_active && missing) {
                double cross = 0, power = 0;
                for (uint32_t j = 1; j < frame_samples; ++j) {
                    cross += (double)ref[j-1]*ref[j];
                    power += (double)ref[j]*ref[j];
                }
                const double fit = power > 0 ? cross/power : 0;
                const float rho = (float)(fit > 1 ? 1 : fit < -1 ? -1 : fit);
                float predicted = ref[0];
                for (uint32_t j = 1; j <= missing; ++j) {
                    const uint32_t slot = (state->pos+AP_AEC_CAP-j)%AP_AEC_CAP;
                    predicted *= rho;
                    state->history[slot] = state->history[slot+AP_AEC_CAP] = predicted;
                }
            }
        ]=])
        string(REPLACE "static uint32_t missing;" "" moved "${energy}")
        set(sample_loop "for (i = 0u; i < frame_samples; ++i) {")
        string(REPLACE "${sample_loop}" "${backfill}\n    ${sample_loop}" predict "${moved}")
        if(moved STREQUAL energy OR predict STREQUAL moved)
            message(FATAL_ERROR "Missing GAP-27-P backfill anchor")
        endif()
        add_executable(f10_swap gap_swap.c ${trace_sources} "${CMAKE_CURRENT_BINARY_DIR}/f10_energy.c")
        list(APPEND probes f10_swap)
        foreach(arm weighted limited paired energy recover deficit bounded predict)
            set(file "${CMAKE_CURRENT_BINARY_DIR}/f10_${arm}.c")
            file(WRITE "${file}" "${observer}${${arm}}")
            add_executable(f10_${arm} gap.c trace_state.c ${trace_sources} "${file}")
            list(APPEND probes f10_${arm})
        endforeach()
    endif()
    foreach(target IN LISTS probes)
        target_compile_features(${target} PRIVATE c_std_11)
        target_compile_definitions(${target} PRIVATE $<TARGET_PROPERTY:audio_pipeline,COMPILE_DEFINITIONS>)
        target_include_directories(${target} PRIVATE $<TARGET_PROPERTY:audio_pipeline,INCLUDE_DIRECTORIES>)
        target_compile_options(${target} PRIVATE -Wall -Wextra -Werror)
        target_link_libraries(${target} PRIVATE m)
    endforeach()
endif()
