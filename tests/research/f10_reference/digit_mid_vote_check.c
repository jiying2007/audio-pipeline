/* Compare two independent streams across history expiry and reactivation. */
#include <follow_stream.c>

int main(void) {
    static follow_stream a, b;
    float quiet[161] = {0}, input[320], silence[320] = {0}, out[160];
    if (follow_init(&a, quiet, 1, 1) || follow_init(&b, quiet, 1, 1)) return 1;
    for (int i = 0; i < 160; ++i)
        input[2*i] = input[2*i+1] = (float)sin(2.*3.141592653589793*5*i/160);
    for (int i = 0; i < 7; ++i) {
        if (follow_step(&a, input, 1, out) < 0 || follow_step(&b, silence, 1, out) < 0) return 2;
        if (a.dsp.low_votes != (((1u << (i+1))-1u) & 31u) || b.dsp.low_votes) return 3;
    }
    if (follow_step(&a, silence, 0, out) || a.dsp.count) return 4;
    if (follow_step(&a, silence, 1, out) < 0 || a.dsp.low_votes) return 5;
    if (follow_step(&a, input, 1, out) < 0 || a.dsp.low_votes != 1u) return 6;
    if (follow_init(&a, quiet, 1, 1) || a.dsp.low_votes) return 7;
    return 0;
}
