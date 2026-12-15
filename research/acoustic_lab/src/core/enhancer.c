#include "acoustic_enhancer.h"
#include "acoustic_stream.h"
#include <stdlib.h>

_Static_assert((int)ECHO_HOP == (int)ACOUSTIC_HOP, "incompatible hops");
struct acoustic_enhancer {
    acoustic_echo *echo;
    acoustic_stream *stream;
    double residual[2*ECHO_HOP];
};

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
    if (!s->echo || !s->stream) {
        enhancer_destroy(s);
        return NULL;
    }
    return s;
}

size_t enhancer_state_bytes(void) {
    return sizeof(acoustic_enhancer)+echo_state_bytes()+acoustic_stream_bytes();
}

int enhancer_reset(acoustic_enhancer *s) {
    if (!s) return -1;
    echo_reset(s->echo);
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
    return acoustic_stream_process(s->stream,left,right,render,s->residual,frames,mono);
}
