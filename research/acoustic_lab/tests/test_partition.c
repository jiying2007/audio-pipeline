#include "acoustic_echo.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"failed line %d\n",__LINE__); return 1; } } while(0)
enum { H=ECHO_HOP, N=80 };
int main(void) {
    acoustic_echo *s=echo_create(ECHO_PARTITIONED);
    CHECK(s);
    int16_t ref[H], l[H], r[H], zero[H]={0};
    static double saved[N][2*H];
    double out[2*H];
    echo_stats stats;
    for (int pass=0; pass<2; ++pass) {
        CHECK(!echo_reset(s));
        unsigned seed=731;
        double initial=0, final=0;
        for (int hop=0; hop<N; ++hop) {
            for (int i=0; i<H; ++i) {
                seed=1664525u*seed+1013904223u;
                ref[i]=(int16_t)((int)(seed>>18)-8192);
                l[i]=ref[i]/2;
                r[i]=-ref[i]/3;
            }
            CHECK(echo_process(s,l,r,ref,H-1,out)==-1);
            CHECK(!echo_process(s,l,r,ref,H,out));
            if (!pass) memcpy(saved[hop],out,sizeof(out));
            else CHECK(!memcmp(saved[hop],out,sizeof(out)));
            for (int i=0; i<2*H; ++i) {
                CHECK(isfinite(out[i]));
                if (!hop) initial+=out[i]*out[i];
                if (hop==N-1) final+=out[i]*out[i];
            }
        }
        CHECK(final<initial*0.01);
        CHECK(!echo_get_stats(s,&stats) && stats.fir_accepted+stats.fir_rejected==N);
        CHECK(!echo_reset(s));
        CHECK(!echo_process(s,l,r,zero,H,out));
        for (int i=0; i<H; ++i) CHECK(out[2*i]==l[i] && out[2*i+1]==r[i]);
        CHECK(!echo_get_stats(s,&stats) && !stats.fir_accepted && stats.fir_rejected==1);
    }
    echo_destroy(s);
    return 0;
}
