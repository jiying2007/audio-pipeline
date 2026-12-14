# FE-F10-171. Keep the controller and gate only the extra mid-band cap.
include("${CMAKE_CURRENT_LIST_DIR}/history_ceiling.cmake")
file(READ "${OUT}/spatial.c" body)
string(REPLACE "static void process_bins(f10_spatial_t *s)" "static void process_bins(f10_spatial_t *s, int cap)" body "${body}")
string(REPLACE "total = fmin(total, history);" "if (cap) total = fmin(total, history);" body "${body}")
string(REPLACE "process_bins(s);" "process_bins(s, 0);" body "${body}")
file(WRITE "${OUT}/spatial.c" "${body}")
file(READ "${BASE}/follow_stream.c" driver)
string(REPLACE "process_bins(s);" [=[const unsigned pos = s->pos;
    const int cap = f->background > 0 && f->reference > 0 &&
        f->level[pos] <= 2*f->background*fmax(1., f->high[pos]/f->reference);
    process_bins(s, cap);]=] updated "${driver}")
if(driver STREQUAL updated OR NOT body MATCHES "if .cap. total")
    message(FATAL_ERROR "Expected cap and stream call")
endif()
file(WRITE "${OUT}/follow_stream.c" "${updated}")
