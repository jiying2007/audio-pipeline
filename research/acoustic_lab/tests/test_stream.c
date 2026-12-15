#include "acoustic_stream.h"
#include "acoustic_spectrum.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

enum { H = ACOUSTIC_HOP };
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d\n", __LINE__); return 1; } } while (0)
int main(void) {
    acoustic_stream *s = acoustic_stream_create();
    acoustic_guard *g = acoustic_create();
    acoustic_spectrum *f = spectrum_create();
    int16_t l[H]={0}, r[H]={0}, ref[H]={0}, actual[H], expected[H], mono[H];
    double pair[2*H]={0};
    CHECK(s && g && f && acoustic_stream_bytes() <= 80*1024);
    printf("stream_bytes=%zu spectrum_bytes=%zu guard_bytes=%zu\n",
           acoustic_stream_bytes(), spectrum_state_bytes(), acoustic_state_bytes());
    int spatial = acoustic_spatial_enabled();
    for (int pass=0; pass<2; ++pass) {
        CHECK(!acoustic_stream_reset(s));
        CHECK(!acoustic_reset(g));
        CHECK(!spectrum_reset(f));
        for (int j=0; j<96; ++j) {
            for (int i=0; i<H; ++i) {
                int k=j*H+i;
                l[i]=(int16_t)((k*3511)%3059-1500);
                r[i]=(int16_t)(l[i]+(k*39)%233-116);
                ref[i]=j < 60 ? 0 : (int16_t)((k*173)%1023-500);
                pair[2*i]=l[i]-ref[i]*0.3;
                pair[2*i+1]=r[i]-ref[i]*0.2;
            }
            if (j==35) {
                CHECK(acoustic_stream_process(s,l,r,NULL,NULL,H-1,actual)==-1);
                CHECK(acoustic_stream_process(s,l,r,ref,NULL,H,actual)==-1);
                CHECK(acoustic_stream_process(s,l,r,NULL,pair,H,actual)==-1);
                CHECK(acoustic_stream_process(s,l,r,NULL,NULL,H,l)==-1);
                double saved=pair[0];
                pair[0]=NAN;
                CHECK(acoustic_stream_process(s,l,r,ref,pair,H,actual)==-1);
                pair[0]=saved;
            }
            CHECK(!acoustic_stream_process(s,l,r,j<60?NULL:ref,j<60?NULL:pair,H,actual));
            CHECK(!spectrum_process(f,pair,H,mono));
            CHECK(!acoustic_process(g,mono,ref,spatial?l:NULL,spatial?r:NULL,expected,H));
            CHECK(!memcmp(actual,expected,sizeof(actual)));
        }
    }
    acoustic_stream_destroy(s);
    acoustic_destroy(g);
    spectrum_destroy(f);
    return 0;
}
