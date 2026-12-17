#include "acoustic_enhancer.h"
#include "acoustic_render_cache.h"
#include <stdio.h>
#include <math.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d\n",__LINE__); return 1; } } while (0)
enum { H=ECHO_HOP, HOPS=60 };
static int clock_tracker_test(void) {
    const int rates[] = {-1500,-100,0,100,1500};
    const uint64_t c = UINT64_MAX-1000000, r = UINT64_C(1)<<60;
    int ppm = 9999;
    CHECK(render_clock_observe(NULL,c,r,&ppm)==-1);
    for (unsigned j=0; j<sizeof(rates)/sizeof(rates[0]); ++j) {
        acoustic_clock_tracker clock = {0};
        ppm = 9999;
        for (int i=0; i<32; ++i) {
            int drift = (int)llround(i*0.016*rates[j]);
            uint64_t sample = r+16000*i+drift+(i%2 ? 1 : -1);
            CHECK(render_clock_observe(&clock,c+16000*i,sample,&ppm)==(i>=4));
            if (i<4) CHECK(ppm==9999);
            if (i>=8) CHECK(ppm>=rates[j]-20 && ppm<=rates[j]+20);
        }
    }
    acoustic_clock_tracker clock = {0};
    CHECK(render_clock_observe(&clock,c,r,NULL)==-1);
    for (int i=0; i<9; ++i)
        CHECK(render_clock_observe(&clock,c+8000*i,r+8000*i,&ppm)==(i==8));
    acoustic_clock_tracker before = clock;
    CHECK(render_clock_observe(&clock,c+64000,r+80000,&ppm)==-1);
    CHECK(render_clock_observe(&clock,c+80000,r,&ppm)==-1);
    CHECK(render_clock_observe(&clock,c+80000,r+80005,&ppm)==-1);
    CHECK(render_clock_observe(&clock,c+80000,r+81000,&ppm)==-1);
    CHECK(render_clock_observe(&clock,c+300000,r+300000,&ppm)==-1);
    CHECK(ppm==0 && !memcmp(&before,&clock,sizeof(clock)));
    CHECK(render_clock_observe(&clock,c+80000,r+80000,&ppm)==1 && ppm==0);
    return 0;
}
static int clocked_loss_test(void) {
    enum { N=ACOUSTIC_RENDER_10MS, FRAMES=104 };
    static acoustic_render_adapter a;
    static int16_t pcm[FRAMES*N];
    const int lengths[]={1,2,9,60};
    for (int i=0;i<FRAMES*N;++i) pcm[i]=(int16_t)(i+1);
    CHECK(render_adapter_skip_to(NULL,1)==-1);
    for (int start=16;start<24;++start) {
        for (int k=0;k<4;++k) {
            int resume=start+lengths[k];
            render_adapter_reset(&a);
            for (int j=0;j<start;++j)
                CHECK(render_adapter_push(&a,j,pcm+j*N,N)>=0);
            CHECK(render_adapter_skip_to(&a,start)==-1);
            CHECK(render_adapter_skip_to(&a,UINT64_MAX)==-1);
            CHECK(render_adapter_skip_to(&a,resume)==0);
            CHECK(render_adapter_skip_to(&a,resume-1)==-1);
            CHECK(render_adapter_push(&a,resume-1,pcm+(resume-1)*N,N)==-1);
            int first=(resume*N+H-1)/H;
            int oldest=(resume*N-1)/H-ACOUSTIC_RENDER_SLOTS+1;
            for (int j=0;j<first;++j) {
                const int16_t *p=render_cache_get(&a.history,j);
                CHECK((p!=NULL)==(j>=oldest && j<start*N/H));
                if (p) CHECK(!memcmp(p,pcm+j*H,H*sizeof(*p)));
            }
            for (int j=resume;j<FRAMES;++j) {
                int end=(j+1)*N/H;
                int rc=render_adapter_push(&a,j,pcm+j*N,N);
                CHECK(rc==(end>j*N/H && end>first));
                CHECK(!render_cache_get(&a.history,first-1));
                if (rc) {
                    const int16_t *p=render_cache_get(&a.history,end-1);
                    CHECK(p && !memcmp(p,pcm+(end-1)*H,H*sizeof(*p)));
                }
            }
        }
    }
    return 0;
}
static int clocked_read_test(void) {
    static acoustic_render_cache cache;
    int16_t pcm[3*H], out[H], saved[H];
    const uint64_t start=31*H;
    const int rates[]={-2000,-100,0,100,2000};
    const unsigned phases[]={0,500000,999999};
    for (int i=0;i<3*H;++i) pcm[i]=(int16_t)(64*i-24576);
    memset(saved,0x5a,sizeof(saved));
    memcpy(out,saved,sizeof(out));
    render_cache_reset(&cache);
    CHECK(!render_cache_push(&cache,31,pcm,H));
    CHECK(!render_cache_push(&cache,33,pcm+2*H,H));
    CHECK(!render_cache_read_clocked(&cache,start+H-1,999999,2000,out,H));
    CHECK(!render_cache_read_clocked(&cache,start,1,0,out,H));
    CHECK(render_cache_read_clocked(&cache,start,1000000,0,out,H)==-1);
    CHECK(render_cache_read_clocked(&cache,start,0,2001,out,H)==-1);
    CHECK(render_cache_read_clocked(&cache,start,0,-2001,out,H)==-1);
    CHECK(render_cache_read_clocked(&cache,UINT64_MAX-H+1,1,0,out,H)==-1);
    CHECK(render_cache_read_clocked(&cache,start,1,0,cache.pcm[0],H)==-1);
    CHECK(!memcmp(saved,out,sizeof(out)));
    CHECK(render_cache_read_clocked(&cache,start,0,-100,out,H)==1);
    render_cache_reset(&cache);
    for (int j=0;j<3;++j) CHECK(!render_cache_push(&cache,31+j,pcm+j*H,H));
    for (int r=0;r<5;++r) for (int p=0;p<3;++p) {
        CHECK(render_cache_read_clocked(&cache,start+H-1,phases[p],rates[r],out,H)==1);
        for (int i=0;i<H;++i) {
            int64_t ticks=(int64_t)(H-1+i)*1000000+phases[p]+i*rates[r];
            int64_t value=64*ticks-24576LL*1000000;
            CHECK(out[i]==(value<0 ? -((-value+500000)/1000000) : (value+500000)/1000000));
        }
    }
    render_cache_reset(&cache);
    for (int i=0;i<H;++i) pcm[i]=i<2 ? INT16_MIN : INT16_MAX;
    CHECK(!render_cache_push(&cache,0,pcm,H));
    CHECK(!render_cache_push(&cache,1,pcm,H));
    CHECK(render_cache_read_clocked(&cache,0,500000,0,out,H)==1);
    CHECK(out[0]==INT16_MIN && out[1]==-1 && out[2]==INT16_MAX);
    return 0;
}

static int sample_window_test(void) {
    static acoustic_render_cache cache;
    int16_t pcm[2*H], out[H], saved[H];
    for (int i=0;i<2*H;++i) pcm[i]=(int16_t)(i+1);
    memset(saved,0x5a,sizeof(saved));
    memcpy(out,saved,sizeof(out));
    const uint64_t first=31*H;
    render_cache_reset(&cache);
    CHECK(!render_cache_push(&cache,31,pcm,H));
    CHECK(render_cache_read_samples(NULL,first,out,H)==-1);
    CHECK(render_cache_read_samples(&cache,first,NULL,H)==-1);
    CHECK(render_cache_read_samples(&cache,first,out,H-1)==-1);
    CHECK(render_cache_read_samples(&cache,UINT64_MAX-H+2,out,H)==-1);
    CHECK(render_cache_read_samples(&cache,first,cache.pcm[0],H)==-1);
    CHECK(!render_cache_read_samples(&cache,first-1,out,H));
    CHECK(!render_cache_read_samples(&cache,first+1,out,H));
    CHECK(!memcmp(out,saved,sizeof(out)));
    CHECK(render_cache_read_samples(&cache,first,out,H)==1);
    CHECK(!memcmp(out,pcm,sizeof(out)));
    CHECK(!render_cache_push(&cache,32,pcm+H,H));
    for (int offset=0;offset<H;++offset) {
        CHECK(render_cache_read_samples(&cache,first+offset,out,H)==1);
        CHECK(!memcmp(out,pcm+offset,sizeof(out)));
    }
    memcpy(saved,out,sizeof(saved));
    CHECK(!render_cache_push(&cache,63,pcm,H));
    CHECK(!render_cache_read_samples(&cache,first+1,out,H));
    CHECK(!memcmp(out,saved,sizeof(out)));
    return 0;
}

/* Playback leads capture by five hops. The read side still needs history
 * from before the lost frame, then consumes the gap and resumed samples. */
static int delayed_capture_test(int offset) {
    enum { N=ACOUSTIC_RENDER_10MS, COUNT=80, LEAD=5, LOST=51 };
    static acoustic_render_adapter adapter;
    static int16_t pcm[(COUNT+LEAD)*H];
    int16_t left[H], right[H], out[H], expected[H];
    acoustic_enhancer *a=enhancer_create(ECHO_PARTITIONED);
    acoustic_enhancer *b=enhancer_create(ECHO_PARTITIONED);
    CHECK(a && b);
    render_adapter_reset(&adapter);
    unsigned seed=120;
    for (int i=0;i<(COUNT+LEAD)*H;++i) {
        seed=1664525u*seed+1013904223u;
        pcm[i]=(int16_t)((int)(seed>>18)-8192);
    }
    int frame=0, misses=0;
    for (int j=0;j<COUNT;++j) {
        while ((frame+1)*N<=(j+1+LEAD)*H) {
            if (frame==LOST) CHECK(!render_adapter_skip_to(&adapter,frame+1));
            else CHECK(render_adapter_push(&adapter,frame,pcm+frame*N,N)>=0);
            ++frame;
        }
        int first=j*H+offset;
        /* The adapter publishes only complete hops. A missing frame
         * invalidates every window touching either unpublished hop. */
        int gap_start=(LOST*N/H)*H;
        int gap_end=(((LOST+1)*N+H-1)/H)*H;
        int valid=first+H<=gap_start || first>=gap_end;
        misses+=!valid;
        const int16_t *ref=pcm+first;
        int16_t window[H];
        CHECK(render_cache_read_samples(&adapter.history,first,window,H)==valid);
        if (valid) CHECK(!memcmp(ref,window,sizeof(window)));
        for (int i=0;i<H;++i) {
            left[i]=ref[i]/2;
            right[i]=ref[i]/3;
        }
        if (!offset) {
            CHECK(!enhancer_process_indexed(a,&adapter.history,j,left,right,NULL,0,H,out));
        } else {
            CHECK(!enhancer_process_valid(a,left,right,valid ? window : NULL,valid,H,out));
        }
        CHECK(!enhancer_process_valid(b,left,right,valid ? ref : NULL,valid,H,expected));
        CHECK(!memcmp(out,expected,sizeof(out)));
    }
    enhancer_destroy(a);
    enhancer_destroy(b);
    CHECK(misses==2+(offset!=0));
    return 0;
}

static int adapter_test(void) {
    enum { N=ACOUSTIC_RENDER_10MS, FRAMES=80 };
    static acoustic_render_adapter adapter;
    static int16_t samples[FRAMES*N];
    CHECK(sizeof(adapter)<=17*1024);
    for (int i=0; i<FRAMES*N; ++i) samples[i]=(int16_t)(i-6400);
    for (int missing=-1; missing<8; ++missing) {
        render_adapter_reset(&adapter);
        CHECK(!render_cache_get(&adapter.history,0));
        CHECK(render_adapter_push(&adapter,0,NULL,N)==-1);
        CHECK(render_adapter_push(&adapter,0,samples,N-1)==-1);
        CHECK(render_adapter_push(&adapter,UINT64_MAX,samples,N)==-1);
        int first=0;
        for (int j=0; j<FRAMES; ++j) {
            if (missing>=0 && j==16+missing) {
                first=((j+1)*N+H-1)/H;
                continue;
            }
            int rc=render_adapter_push(&adapter,j,samples+j*N,N);
            int end=(j+1)*N/H;
            CHECK(rc==(end>j*N/H && end>first));
            CHECK(render_adapter_push(&adapter,j,samples,N)==-1);
            if (j) CHECK(render_adapter_push(&adapter,j-1,samples,N)==-1);
            CHECK(!render_cache_get(&adapter.history,end));
            if (rc) {
                const int16_t *hop=render_cache_get(&adapter.history,end-1);
                CHECK(hop && !memcmp(hop,samples+(end-1)*H,H*sizeof(*hop)));
            }
            if (first) CHECK(!render_cache_get(&adapter.history,first-1));
        }
        CHECK(!render_cache_get(&adapter.history,0));
    }
    render_adapter_reset(&adapter);
    CHECK(!render_cache_get(&adapter.history,49));
    return 0;
}

int main(void) {
    CHECK(!adapter_test());
    CHECK(!clocked_loss_test());
    CHECK(!sample_window_test());
    CHECK(!clocked_read_test());
    CHECK(!clock_tracker_test());
    CHECK(!delayed_capture_test(0));
    CHECK(!delayed_capture_test(73));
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
    a=enhancer_create(ECHO_PARTITIONED);
    b=enhancer_create(ECHO_PARTITIONED);
    CHECK(a && b && !enhancer_mode_bytes((echo_mode)-1));
    CHECK(enhancer_mode_bytes(ECHO_PARTITIONED)<enhancer_state_bytes());
    CHECK(enhancer_process_valid(a,left,right,NULL,1,H,out)==-1);
    CHECK(enhancer_process_valid(a,left,right,render,2,H,out)==-1);
    for (int pass=0; pass<2; ++pass) {
        CHECK(!enhancer_reset(a) && !enhancer_reset(b));
#ifdef ACOUSTIC_ACTIVITY
        float probability;
        int active;
        CHECK(enhancer_activity(a,&probability,&active)==-1);
#endif
        for (int j=0; j<HOPS; ++j) {
            int valid=j>=11 && (j<25 || j>=32);
            int16_t other[H];
            CHECK(!enhancer_process_valid(a,left,right,render,valid,H,out));
            CHECK(!enhancer_process(b,left,right,valid ? render : zero,H,other));
            CHECK(!memcmp(out,other,sizeof(out)));
            if (pass) CHECK(!memcmp(saved[j],out,sizeof(out)));
            else memcpy(saved[j],out,sizeof(out));
#ifdef ACOUSTIC_ACTIVITY
            CHECK(!enhancer_activity(a,&probability,&active));
            CHECK(probability>=0 && probability<=1 && (active==0 || active==1));
#endif
#ifdef ACOUSTIC_LEVEL
            for (int i=0;i<H;++i) CHECK(out[i]>=-29205 && out[i]<=29205);
#endif
        }
    }
    enhancer_destroy(a);
    enhancer_destroy(b);
    enhancer_destroy(NULL);
    static acoustic_render_cache cache;
    CHECK(sizeof(cache)<=17*1024);
    CHECK(!render_cache_get(&cache,0));
    CHECK(render_cache_push(&cache,0,NULL,H)==-1);
    CHECK(render_cache_push(&cache,0,left,H-1)==-1);
    CHECK(!render_cache_push(&cache,0,left,H));
    CHECK(!render_cache_push(&cache,31,right,H));
    CHECK(render_cache_push(&cache,31,left,H)==-1);
    CHECK(render_cache_push(&cache,30,left,H)==-1);
    CHECK(!memcmp(render_cache_get(&cache,0),left,sizeof(left)));
    CHECK(!render_cache_get(&cache,32));
    CHECK(!render_cache_push(&cache,33,left,H));
    CHECK(!render_cache_get(&cache,0) && !render_cache_get(&cache,1));
    CHECK(!render_cache_push(&cache,UINT64_MAX,zero,H));
    CHECK(!memcmp(render_cache_get(&cache,UINT64_MAX),zero,sizeof(zero)));
    CHECK(!render_cache_get(&cache,31));
    render_cache_reset(&cache);
    CHECK(!render_cache_get(&cache,UINT64_MAX));
    a=enhancer_create(ECHO_PARTITIONED);
    b=enhancer_create(ECHO_PARTITIONED);
    CHECK(a && b);
    CHECK(enhancer_process_indexed(a,&cache,0,left,right,NULL,2,H,out)==-1);
    unsigned seed=116;
    for (int j=0; j<100; ++j) {
        int16_t other[H];
        for (int i=0; i<H; ++i) {
            seed=1664525u*seed+1013904223u;
            render[i]=(int16_t)((int)(seed>>18)-8192);
            left[i]=right[i]=render[i]/2;
        }
        int valid=j<60 || j>=80;
        if (j!=65) CHECK(!render_cache_push(&cache,j,render,H));
        const int16_t *primary=j==82 ? zero : render;
        CHECK(!enhancer_process_indexed(a,&cache,j,left,right,valid ? primary : NULL,
                                        valid,H,out));
        CHECK(!enhancer_process(b,left,right,j==65 ? zero : primary,H,other));
        CHECK(!memcmp(out,other,sizeof(out)));
    }
    enhancer_destroy(a);
    enhancer_destroy(b);
    return 0;
}
