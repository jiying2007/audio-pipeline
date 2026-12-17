#define _POSIX_C_SOURCE 200809L
#include "acoustic_enhancer.h"
#include "acoustic_stream.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <errno.h>
#ifdef COST_SWITCH_COUNTS
#include <sys/resource.h>
#endif

enum { H=ECHO_HOP, COUNT=160, START=45 };
#ifdef STAGE_REPORT
#include "acoustic_spectrum.h"
static uint64_t cost[3], peak[3];
static int calls[3];
static uint64_t thread_now(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts)) exit(6);
    return (uint64_t)ts.tv_sec*1000000000+ts.tv_nsec;
}
static int record_stage(int k, uint64_t start, int rc) {
    uint64_t span=thread_now()-start;
    cost[k]+=span;
    if (span>peak[k]) peak[k]=span;
    ++calls[k];
    return rc;
}
extern __typeof__(echo_process) __real_echo_process;
extern __typeof__(spectrum_process) __real_spectrum_process;
extern __typeof__(acoustic_process) __real_acoustic_process;
int __wrap_echo_process(acoustic_echo *s,const int16_t *l,const int16_t *r,
                        const int16_t *ref,size_t n,double *out) {
    uint64_t start=thread_now();
    return record_stage(0,start,__real_echo_process(s,l,r,ref,n,out));
}
int __wrap_spectrum_process(acoustic_spectrum *s,const double *pair,size_t n,int16_t *out) {
    uint64_t start=thread_now();
    return record_stage(1,start,__real_spectrum_process(s,pair,n,out));
}
int __wrap_acoustic_process(acoustic_guard *s,const int16_t *mono,const int16_t *ref,
                            const int16_t *l,const int16_t *r,int16_t *out,size_t n) {
    uint64_t start=thread_now();
    return record_stage(2,start,__real_acoustic_process(s,mono,ref,l,r,out,n));
}
#endif
static uint64_t now_ns(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC,&ts)) exit(2);
    return (uint64_t)ts.tv_sec*1000000000+ts.tv_nsec;
}
static int compare(const void *a, const void *b) {
    uint64_t x=*(const uint64_t *)a,y=*(const uint64_t *)b;
    return (x>y)-(x<y);
}
static void summarize(const uint64_t *t, int n) {
    uint64_t times[COUNT], total=0;
    int misses=0;
    for (int i=0;i<n;++i) {
        times[i]=t[i];
        total+=t[i];
        misses+=t[i]>16000000;
    }
    qsort(times,n,sizeof(*times),compare);
    printf("{\"hops\":%d,\"over_16ms\":%d,\"p99_ns\":%" PRIu64
           ",\"max_ns\":%" PRIu64 ",\"rtf\":%.6f}",n,misses,
           times[(99*n+99)/100-1],times[n-1],(double)total/(16000000.*n));
}
int main(void) {
#ifdef COST_PACED
    uint64_t thread[COUNT], response[COUNT], release=0;
#ifdef COST_SWITCH_COUNTS
    long voluntary[COUNT], involuntary[COUNT];
#endif
#endif
    static int16_t ref[COUNT*H], left[H], right[H], out[H];
    uint64_t elapsed[COUNT];
#ifdef COST_STREAM
    acoustic_stream *s=acoustic_stream_create();
    size_t bytes=acoustic_stream_bytes();
#else
#ifdef COST_SPARSE
    acoustic_enhancer *s=enhancer_create(ECHO_SPARSE);
#elif defined(COST_PARTITIONED)
    acoustic_enhancer *s=enhancer_create(ECHO_PARTITIONED);
#else
    acoustic_enhancer *s=enhancer_create(ECHO_CORRECTED);
#endif
#ifdef COST_PARTITIONED
    size_t bytes=enhancer_mode_bytes(ECHO_PARTITIONED);
#else
    size_t bytes=enhancer_state_bytes();
#endif
#endif
    if (!s) return 1;
    uint32_t rng=731, hash=2166136261u;
#ifdef CPU_REPORT
    struct timespec cpu_start,cpu_end;
    if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&cpu_start)) return 2;
#endif
    for (int i=0;i<COUNT*H;++i) {
        rng=1664525u*rng+1013904223u;
        ref[i]=(int16_t)((int)(rng>>18)-8192);
    }
#ifdef COST_COLORED
    /* Reverse traversal keeps past samples intact for the causal FIR. */
    for (int i=COUNT*H-1;i>=0;--i) {
        int sum=0;
        for (int j=0;j<10 && j<=i;++j) sum+=ref[i-j];
        ref[i]=(int16_t)(sum/5);
    }
#endif
    for (int j=0;j<COUNT;++j) {
        for (int i=0;i<H;++i) {
            int t=j*H+i, a=0,b=0;
#ifdef COST_MOTION
            if (t>=72) a=3*ref[t-72]/4;
            if (t>=87) b=23*ref[t-87]/50;
            if (j>=82 && j<100) {
                a+=ref[t]/320;
                b+=(ref[t]+ref[t-1])/640;
            }
            left[i]=(int16_t)a;
            right[i]=(int16_t)b;
#elif defined(COST_SWITCH)
            int lag=j<90 ? 173 : 266;
            if (t>=lag) a=3*ref[t-lag];
            if (t>lag) b=3*ref[t-lag-1];
            if (t>=lag+329) a+=ref[t-lag-329];
            if (t>lag+329) b+=ref[t-lag-330];
            left[i]=(int16_t)(a/6);
            right[i]=(int16_t)(b/6);
#else
            for (int k=0;k<24;++k) {
                int lag=64+17*k;
                if (t>=lag) a+=ref[t-lag];
                if (t>lag) b+=ref[t-lag-1];
            }
            left[i]=(int16_t)(a/10);
            right[i]=(int16_t)(b/12);
#endif
        }
#ifdef COST_PACED
        if (!j) release=now_ns();
        struct timespec due={release/1000000000,release%1000000000};
        int rc;
        do {
            rc=clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&due,NULL);
        } while (rc==EINTR);
        if (rc) return 6;
#ifdef COST_SWITCH_COUNTS
        /* Exclude the deliberate sleep. These samples bracket the clock
         * reads too, so switches cannot be assigned to a DSP stage. */
        struct rusage before, after;
        if (getrusage(RUSAGE_THREAD,&before)) return 6;
#endif
        struct timespec begin,end;
        if (clock_gettime(CLOCK_THREAD_CPUTIME_ID,&begin)) return 6;
#endif
        uint64_t start=now_ns();
#ifdef COST_STREAM
        if (acoustic_stream_process(s,left,right,NULL,NULL,H,out)) return 3;
#elif defined(COST_MOTION)
        if (enhancer_process_valid(s,left,right,ref+j*H,j<80 || j>=100,H,out)) return 3;
#else
        if (enhancer_process(s,left,right,ref+j*H,H,out)) return 3;
#endif
        elapsed[j]=now_ns()-start;
#ifdef COST_PACED
        response[j]=start+elapsed[j]-release;
        release+=16000000;
        if (clock_gettime(CLOCK_THREAD_CPUTIME_ID,&end)) return 6;
#ifdef COST_SWITCH_COUNTS
        if (getrusage(RUSAGE_THREAD,&after)) return 6;
        voluntary[j]=after.ru_nvcsw-before.ru_nvcsw;
        involuntary[j]=after.ru_nivcsw-before.ru_nivcsw;
        if (voluntary[j]<0 || involuntary[j]<0) return 6;
#endif
        thread[j]=(uint64_t)((int64_t)(end.tv_sec-begin.tv_sec)*1000000000+
                             end.tv_nsec-begin.tv_nsec);
#endif
        for (int i=0;i<H;++i) hash=(hash^(uint16_t)out[i])*16777619u;
    }
    echo_stats stats={0};
#ifdef CPU_REPORT
    if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&cpu_end)) return 2;
    double cpu=(cpu_end.tv_sec-cpu_start.tv_sec)+(cpu_end.tv_nsec-cpu_start.tv_nsec)*1e-9;
    printf("{\"cpu_s\":%.9f,\"core_fraction\":%.6f,\"phase_mean_ms\":[",cpu,cpu/(COUNT*.016));
    for (int k=0;k<5;++k) {
        uint64_t sum=0;
        for (int i=START+k;i<COUNT;i+=5) sum+=elapsed[i];
        printf("%s%.6f",k?",":"",sum*5e-6/(COUNT-START));
    }
    printf("]");
#ifdef STAGE_REPORT
    const char *stage[]={"echo","spectrum","guard"};
    for (int k=0; k<3; ++k) {
        if (calls[k]!=COUNT) return 7;
        printf(",\"%s\":{\"calls\":%d,\"cpu_ns\":%" PRIu64 ",\"max_ns\":%" PRIu64 "}",
               stage[k],calls[k],cost[k],peak[k]);
    }
#endif
#ifdef COST_PACED
    printf(",\"thread_steady\":");
    summarize(thread+START,COUNT-START);
    printf(",\"response_steady\":");
    summarize(response+START,COUNT-START);
    /* Decompose misses after measurement. Start lag includes backlog from
     * prior hops. Wall time includes any preemption during processing. */
    uint64_t lag[COUNT];
    int cpu_miss=0, late_start=0, wall_miss=0, combined=0;
    for (int i=START; i<COUNT; ++i) {
        if (response[i]<elapsed[i]) return 6;
        lag[i]=response[i]-elapsed[i];
        if (response[i]<=16000000) continue;
        if (thread[i]>16000000) ++cpu_miss;
        else if (lag[i]>=16000000) ++late_start;
        else if (elapsed[i]>16000000) ++wall_miss;
        else ++combined;
    }
    printf(",\"start_lag_steady\":");
    summarize(lag+START,COUNT-START);
    printf(",\"misses\":{\"cpu\":%d,\"late_start\":%d,\"wall\":%d,\"combined\":%d}",
           cpu_miss,late_start,wall_miss,combined);
    /* Compute only after the timed run. The previous completion can
     * explain part of a late start. The rest includes preparation,
     * timer wakeup and scheduling, without assigning a root cause. */
    printf(",\"deadline_misses\":[");
    int printed=0;
    for (int i=START; i<COUNT; ++i) {
        if (response[i]<=16000000) continue;
        uint64_t carry=response[i-1]>16000000 ? response[i-1]-16000000 : 0;
        if (carry>lag[i]) return 6;
        printf("%s{\"hop\":%d,\"thread_ns\":%" PRIu64 ",\"wall_ns\":%" PRIu64
               ",\"carry_ns\":%" PRIu64 ",\"other_start_ns\":%" PRIu64
               ",\"response_ns\":%" PRIu64 "}",printed++ ? "," : "",i,
               thread[i],elapsed[i],carry,lag[i]-carry,response[i]);
    }
    printf("]");
    if (printed!=cpu_miss+late_start+wall_miss+combined) return 6;
#ifdef COST_SWITCH_COUNTS
    printf(",\"thread_switches\":[");
    for (int i=START; i<COUNT; ++i) {
        printf("%s{\"hop\":%d,\"voluntary\":%ld,\"involuntary\":%ld,"
               "\"thread_ns\":%" PRIu64 ",\"wall_ns\":%" PRIu64
               ",\"response_ns\":%" PRIu64 "}",i==START ? "" : ",",i,
               voluntary[i],involuntary[i],thread[i],elapsed[i],response[i]);
    }
    printf("]");
#endif
#ifdef COST_MOTION
    printf(",\"motion_thread\":");
    summarize(thread+80,20);
    printf(",\"motion_response\":");
    summarize(response+80,20);
#endif
#ifdef COST_SWITCH
    printf(",\"switch_thread\":");
    summarize(thread+90,8);
    printf(",\"switch_response\":");
    summarize(response+90,8);
#endif
#endif
    printf(",\"run\":");
#endif
#ifndef COST_STREAM
    if (enhancer_get_stats(s,&stats)) return 4;
#endif
    printf("{\"state_bytes\":%zu,\"checksum\":%" PRIu32 ",\"accepted\":%" PRIu64
           ",\"rejected\":%" PRIu64 ",\"all\":",bytes,hash,
           stats.fir_accepted,stats.fir_rejected);
    summarize(elapsed,COUNT);
    printf(",\"steady\":");
    summarize(elapsed+START,COUNT-START);
    puts("}");
#ifdef CPU_REPORT
    puts("}");
#endif
#ifdef COST_STREAM
    acoustic_stream_destroy(s);
    return 0;
#else
    enhancer_destroy(s);
#ifdef COST_SPARSE
    return stats.sparse_updates==26 && !stats.fir_accepted && !stats.fir_rejected ? 0 : 5;
#elif defined(COST_MOTION)
    /* The gap and first recovery hop do not update the filter. */
    return stats.fir_accepted==COUNT-21 && stats.fir_rejected==21 ? 0 : 5;
#elif defined(COST_PARTITIONED)
#ifdef ACOUSTIC_TRACK
    return stats.fir_accepted && stats.fir_rejected &&
           stats.fir_accepted+stats.fir_rejected==COUNT ? 0 : 5;
#else
    return stats.fir_accepted==COUNT && !stats.fir_rejected ? 0 : 5;
#endif
#else
    return stats.fir_accepted+stats.fir_rejected==23 ? 0 : 5;
#endif
#endif
}
