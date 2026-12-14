/* Host observer only. The pipeline reuses its mono buffer after this call. */
#include "activity/ap_activity.h"
#include <stdio.h>
#include <stdlib.h>

void __real_ap_activity_process(ap_activity_state_t *, float, float, ap_activity_result_t *);

void __wrap_ap_activity_process(ap_activity_state_t *s, float mic, float ref,
                                ap_activity_result_t *r) {
    __real_ap_activity_process(s, mic, ref, r);
    const float row[] = {mic, ref, s->smoothed_mic_energy, s->smoothed_reference_energy,
                         s->double_talk_ratio, s->hangover_frames, s->double_talk_hangover,
                         r->far_end_active, r->double_talk_active};
    if (fwrite(row, sizeof(row), 1, stderr) != 1) exit(8);
}
