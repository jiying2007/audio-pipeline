#include "acoustic_enhancer.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d\n",__LINE__); return 1; } } while (0)
enum { H=ECHO_HOP, HOPS=60 };
int main(void) {
    acoustic_enhancer *a=enhancer_create(ECHO_CORRECTED), *b=enhancer_create(ECHO_SPARSE);
    CHECK(a && b && !echo_create((echo_mode)42));
    CHECK(echo_state_bytes()<=978304-128*1024);
    printf("echo_bytes=%zu total_bytes=%zu\n", echo_state_bytes(), enhancer_state_bytes());
    static int16_t saved[HOPS][H];
    int16_t left[H], right[H], render[H], out[H], zero[H]={0};
    echo_stats stats;
    CHECK(enhancer_reset(NULL)==-1 && enhancer_get_stats(a,NULL)==-1);
    for (int pass=0; pass<2; ++pass) {
        CHECK(!enhancer_reset(a));
        CHECK(!enhancer_get_stats(a,&stats) && !stats.sparse_updates && !stats.fir_accepted &&
              !stats.fir_rejected);
        unsigned seed=731;
        for (int j=0; j<HOPS; ++j) {
            for (int i=0; i<H; ++i) {
                seed=1664525u*seed+1013904223u;
                render[i]=(int16_t)((int)(seed>>18)-8192);
                left[i]=render[i]/2;
                right[i]=render[i]/3;
            }
            if (pass && j==45) {
                CHECK(enhancer_process(a,left,right,render,H-1,out)==-1);
                CHECK(enhancer_process(a,left,right,NULL,H,out)==-1);
                CHECK(enhancer_process(a,left,right,render,H,right)==-1);
                CHECK(enhancer_process(a,left,right,render,H,NULL)==-1);
            }
            CHECK(!enhancer_process(a,left,right,render,H,out));
            if (j<2) CHECK(!memcmp(out,zero,sizeof(out)));
            if (!pass) memcpy(saved[j],out,sizeof(out));
            else CHECK(!memcmp(saved[j],out,sizeof(out)));
            CHECK(!enhancer_process(b,zero,zero,zero,H,out));
            CHECK(!memcmp(out,zero,sizeof(out)));
        }
        CHECK(!enhancer_get_stats(a,&stats) && stats.sparse_updates>0);
        CHECK(stats.fir_rejected+stats.fir_accepted==3);
    }
    enhancer_destroy(a);
    enhancer_destroy(b);
    enhancer_destroy(NULL);
    return 0;
}
