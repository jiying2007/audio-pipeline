/* Compile alongside the generated probe, keeping the actual frame layout. */
#define main probe_main
#include "direction.c"
#undef main

int main(void) {
    static stream s;
    ap_ns_state_t *ns = &s.core.ns;
    int16_t *mic = s.shadow.mic + WINDOW-HOP;
    int16_t ref[HOP] = {0};
    s.shadow.k = LAGS-1;
    unsigned char *base = (unsigned char *)&ns->spectrum + (END-HOP-s.shadow.k)*sizeof(int16_t);
    if (quantized_echo(&s, ns)) return 1;
    ref[0] = 1;
    ref[1] = -1;
    mic[1] = -1;
    memcpy(base, ref, sizeof(ref));
    if (!quantized_echo(&s, ns)) return 2; /* only gain 0.5 intersects */
    mic[1] = -2;
    if (quantized_echo(&s, ns)) return 3;
    ref[0] = mic[0] = INT16_MIN;
    ref[1] = mic[1] = INT16_MAX;
    memcpy(base, ref, sizeof(ref));
    if (!quantized_echo(&s, ns)) return 4;
    mic[HOP-1] = 1;
    if (quantized_echo(&s, ns)) return 5;
    mic[HOP-1] = 0;
    mic[1] -= 2;
    return quantized_echo(&s, ns) ? 6 : 0;
}
