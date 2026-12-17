#include "acoustic_enhancer.h"
#include "acoustic_stream.h"
#include <stdlib.h>
#ifdef ACOUSTIC_ACTIVITY
#include "enhance/ap_enhance.h"
#include <math.h>
#endif

_Static_assert((int)ECHO_HOP == (int)ACOUSTIC_HOP, "incompatible hops");
struct acoustic_enhancer {
    acoustic_echo *echo;
    acoustic_stream *stream;
    double residual[2*ECHO_HOP];
#ifdef ACOUSTIC_ACTIVITY
    ap_vad_state_t vad;
    ap_vad_result_t decision;
    int ready;
#ifdef ACOUSTIC_LEVEL
    ap_agc_state_t agc;
    unsigned far;
#endif
#endif
};

#ifdef ACOUSTIC_ACTIVITY
static void activity_reset(acoustic_enhancer *s) {
    ap_vad_init(&s->vad);
    s->ready=0;
#ifdef ACOUSTIC_LEVEL
    ap_agc_init(&s->agc,-20.f,-1.f);
    s->far=0;
#endif
}

int enhancer_activity(const acoustic_enhancer *s, float *probability, int *active) {
    if (!s || !s->ready || !probability || !active) return -1;
    *probability=s->decision.probability;
    *active=s->decision.active;
    return 0;
}
#endif

void enhancer_destroy(acoustic_enhancer *s) {
    if (!s) return;
    echo_destroy(s->echo);
    acoustic_stream_destroy(s->stream);
    free(s);
}

acoustic_enhancer *enhancer_create(echo_mode mode) {
    acoustic_enhancer *s=malloc(sizeof(*s));
    if (!s) return NULL;
    s->echo=echo_create(mode);
    s->stream=acoustic_stream_create();
#ifdef ACOUSTIC_ACTIVITY
    activity_reset(s);
#endif
    if (!s->echo || !s->stream) {
        enhancer_destroy(s);
        return NULL;
    }
    return s;
}

size_t enhancer_state_bytes(void) {
    return enhancer_mode_bytes(ECHO_CORRECTED);
}

size_t enhancer_mode_bytes(echo_mode mode) {
    size_t bytes=echo_mode_bytes(mode);
    return bytes ? sizeof(acoustic_enhancer)+bytes+acoustic_stream_bytes() : 0;
}

int enhancer_reset(acoustic_enhancer *s) {
    if (!s) return -1;
    echo_reset(s->echo);
#ifdef ACOUSTIC_ACTIVITY
    activity_reset(s);
#endif
    return acoustic_stream_reset(s->stream);
}

int enhancer_get_stats(const acoustic_enhancer *s, echo_stats *stats) {
    return s ? echo_get_stats(s->echo,stats) : -1;
}

int enhancer_process(acoustic_enhancer *s, const int16_t *left, const int16_t *right,
                     const int16_t *render, size_t frames, int16_t *mono) {
    if (!s || !left || !right || !mono || !render || frames!=ECHO_HOP) return -1;
    const int16_t *inputs[]={left,right,render};
    for (int i=0; i<3; ++i) {
        uintptr_t a=(uintptr_t)inputs[i], b=(uintptr_t)mono;
        if ((a>b ? a-b : b-a)<frames*sizeof(int16_t)) return -1;
    }
    if (echo_process(s->echo,left,right,render,frames,s->residual)) return -1;
    int rc=acoustic_stream_process(s->stream,left,right,render,s->residual,frames,mono);
#ifdef ACOUSTIC_ACTIVITY
    if (rc) return rc;
    float x[ECHO_HOP];
    for (int i=0; i<ECHO_HOP; ++i) x[i]=mono[i]/32768.f;
    ap_vad_process(&s->vad,x,ECHO_HOP,0.f,0,&s->decision);
    s->ready=1;
#ifdef ACOUSTIC_LEVEL
    unsigned far=0;
    for (int i=0; i<ECHO_HOP; ++i) far|=render[i]!=0;
    s->far=((s->far<<1)|far)&7u;
    ap_agc_process_controlled(&s->agc,x,ECHO_HOP,s->decision.active && !(s->far&4u));
    for (int i=0; i<ECHO_HOP; ++i) {
        float level=x[i]*32768.f;
#ifdef ACOUSTIC_SOFT_GAIN
        if (fabsf(level)>fabsf((float)mono[i]))
            level=mono[i]+(level-mono[i])*0.125f;
#endif
        mono[i]=(int16_t)lrintf(level);
    }
#endif
#endif
    return rc;
}

int enhancer_process_valid(acoustic_enhancer *s, const int16_t *left, const int16_t *right,
                           const int16_t *render, int valid, size_t frames, int16_t *mono) {
    static const int16_t missing[ECHO_HOP]={0};
    if (valid!=0 && valid!=1) return -1;
    return enhancer_process(s,left,right,valid ? render : missing,frames,mono);
}
