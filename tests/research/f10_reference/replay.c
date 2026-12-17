/* Isolated, offline replay of one fixed pre-NS stream. No labels in
 * deployable arms. Oracle flags are accepted only as explicit modes. */
#include "enhance/ap_enhance.h"
#include "dsp/ap_dsp.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

enum mode { NORMAL, ORACLE_FREEZE, POSTERIOR, VOICE_BAND, ORACLE_ONSET, TRACK, JOINT };
static enum mode arm;
static int double_talk;
static int residual_gate;
static int pitch_gate;

/* FE-F10-17-P. A single causal stream per process. */
static int changing_period(const float *x) {
    static float last[160];
    static double last_power, history[10];
    static int count;
    double power = 0, adjacent = 0, cross = 0;
    for (int i = 0; i < 160; ++i) {
        power += (double)x[i]*x[i];
        if (i) adjacent += (double)x[i]*x[i-1];
        cross += (double)x[i]*last[i];
    }
    const double a = power - (double)x[0]*x[0];
    const double b = power - (double)x[159]*x[159];
    if (power <= 160e-7 || adjacent <= 0.9*sqrt(a*b)) {
        last_power = 0;
        count = 0;
        return 0;
    }
    if (last_power > 0) {
        if (count == 10) {
            memmove(history, history+1, 9*sizeof(double));
            --count;
        }
        history[count++] = cross / sqrt(last_power*power);
    }
    last_power = power;
    memcpy(last, x, sizeof(last));
    if (count < 10) return 0;
    double diff = 0;
    for (int i = 0; i < 5; ++i) diff += history[i+5]-history[i];
    return fabs(diff)/5 > 0.05;
}

/* FE-F10-18-M. Non-overlapping peak comparison at 2 kHz, host only. */
static float bin_power(ap_complex_t z) {
    return z.re*z.re + z.im*z.im;
}

static double dominant_bin(const float *samples) {
    ap_complex_t z[512] = {{0}};
    for (int i = 0; i < 400; ++i)
        z[i].re = samples[i]*(float)(0.5-0.5*cos(6.283185307179586*i/399));
    ap_fft(z, 512, 0);
    int peak = 1;
    double total = 0;
    for (int i = 0; i <= 256; ++i) {
        total += bin_power(z[i]);
        if (i && i < 256 && bin_power(z[i]) > bin_power(z[peak])) peak = i;
    }
    if (total <= 1e-20 || bin_power(z[peak]) < total/4) return -1;
    const double a = log(bin_power(z[peak-1])+1e-30);
    const double b = log(bin_power(z[peak])+1e-30);
    const double c = log(bin_power(z[peak+1])+1e-30);
    if (b < a || b < c || a-2*b+c >= 0) return -1;
    return peak + 0.5*(a-c)/(a-2*b+c);
}

static int moving_peak(const float *filtered) {
    static float samples[400];
    static double bins[20];
    static int frames, index;
    memmove(samples, samples+20, 380*sizeof(float));
    for (int i = 0; i < 20; ++i) samples[380+i] = filtered[8*i+7];
    if (frames < 40) ++frames;
    const double old = bins[index];
    const double now = frames < 20 ? -1 : dominant_bin(samples);
    bins[index] = now;
    index = (index+1)%20;
    return frames >= 40 && now >= 0 && old >= 0 && fabs(now-old) >= 1;
}

/* Only the period detector sees this causal moving average. */
static int filtered_period(const float *x) {
    static float past[8];
    static double sum;
    float filtered[160];
    for (int i = 0; i < 160; ++i) {
        const int j = i % 8; /* 160 samples is an integer number of rings. */
        sum += (double)x[i] - past[j];
        past[j] = x[i];
        filtered[i] = (float)(sum / 8);
    }
    const int change = changing_period(filtered);
    if (pitch_gate == 3) {
        const int moving = moving_peak(filtered);
        return moving && change;
    }
    return change;
}

/* One stream per process, using only the current pre-NS frame and past power. */
static int residual_attack(const float *x) {
    static double average;
    double power = 0, cross = 0, now = 0, prev = 0;
    for (int i = 0; i < 160; ++i) {
        power += (double)x[i]*x[i];
        if (i) {
            cross += (double)x[i]*x[i-1];
            now += (double)x[i]*x[i];
            prev += (double)x[i-1]*x[i-1];
        }
    }
    const int attack = cross > 0.9*sqrt(now*prev) && power > 4*average;
    average += (power-average)/50;
    return attack;
}

static void controlled_update(ap_noise_tracker_state_t *state, uint32_t k, float power,
                              ap_noise_tracker_result_t *result) {
    const float old = state->estimate[k];
    /* Each invocation replays one stream, with one update per bin per frame. */
    static float previous[AP_NS_BINS_MAX];
    const int rising = power > previous[k];
    previous[k] = power;
    ap_noise_tracker_update(state, k, power, result);
    const int speech = result->speech_probability > 0.35f;
    /* 512-point FFT at 16 kHz. Bins 10 through 108 lie in 300..3400 Hz. */
    if (state->frame >= 20 && old > 0.0f &&
        ((arm == ORACLE_FREEZE && state->frame >= 200) ||
         (arm == POSTERIOR && speech) ||
         (arm == TRACK && speech && rising) ||
         (arm == JOINT && speech && double_talk) ||
         (arm == VOICE_BAND && speech && k >= 10 && k <= 108))) {
        state->estimate[k] = old;
        result->noise = old;
    }
}

/* Only this translation unit redirects the update. The unmodified library
 * supplies the tracker, FFT and windows for the configured estimator. */
#define ap_noise_tracker_update controlled_update
#define ap_ns_init replay_ns_init
#define ap_ns_process replay_ns_process
#include "enhance/ap_ns.c"

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    if (!strcmp(argv[1], "--estimator")) {
#if defined(AP_BUILD_NS_EMA)
        return puts("EMA") < 0;
#elif defined(AP_BUILD_NS_MCRA)
        return puts("MCRA") < 0;
#else
#error "Unsupported F10 replay estimator"
#endif
    }
    if (!strcmp(argv[1], "normal")) arm = NORMAL;
#if defined(AP_BUILD_NS_EMA)
    else if (!strcmp(argv[1], "oracle-freeze")) arm = ORACLE_FREEZE;
    else if (!strcmp(argv[1], "posterior")) arm = POSTERIOR;
    else if (!strcmp(argv[1], "track")) arm = TRACK;
    else if (!strcmp(argv[1], "joint")) arm = JOINT;
    else if (!strcmp(argv[1], "period")) {
        arm = JOINT;
        pitch_gate = 1;
    }
    else if (!strcmp(argv[1], "filtered")) {
        arm = JOINT;
        pitch_gate = 2;
    }
    else if (!strcmp(argv[1], "moving")) {
        arm = JOINT;
        pitch_gate = 3;
    }
    else if (!strcmp(argv[1], "residual")) {
        arm = JOINT;
        residual_gate = 1;
    }
    else if (!strcmp(argv[1], "band")) arm = VOICE_BAND;
    else if (!strcmp(argv[1], "oracle-onset")) arm = ORACLE_ONSET;
#endif
    else return 1;
    ap_ns_state_t state;
    replay_ns_init(&state, 160);
    if (state.nfft != 512) return 2;
    for (int frame = 0; frame < 400; ++frame) {
        float in[323], out[160];
        ap_ns_result_t result;
        if (fread(in, sizeof(in), 1, stdin) != 1) return 3;
        for (int i = 0; i < 323; ++i)
            if (!isfinite(in[i])) return 4;
        if (in[0] < 0.02f || in[0] > 1.0f || (in[1] != 0 && in[1] != 1) ||
            (in[2] != 0 && in[2] != 1)) return 4;
        const int res = !(arm == ORACLE_ONSET && frame >= 200 && frame < 210);
        double_talk = (int)in[2];
        if (residual_gate) double_talk |= residual_attack(in+3);
        if (pitch_gate) {
            const int extra = (pitch_gate >= 2 ? filtered_period(in+3) : changing_period(in+3))
                              && !double_talk;
            if (fputc(extra, stderr) == EOF) return 5;
            double_talk |= extra;
        }
        replay_ns_process(&state, AP_ENHANCE_FULL, in[0], in+3, in+163, out, 160,
                          res, (int)in[1], (int)in[2], &result);
        if (fwrite(out, sizeof(out), 1, stdout) != 1 ||
            fwrite(state.noise_tracker.estimate, sizeof(float), 257, stdout) != 257) return 5;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 6;
}
