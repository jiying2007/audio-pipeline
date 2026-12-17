/* Reference-oriented streaming echo estimator. All FFT storage is per stream. */
#include "acoustic_echo.h"
#include <complex.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#ifdef ACOUSTIC_VECTOR
#include <arm_neon.h>
#endif

enum {
    STEP = 5*ECHO_HOP, HISTORY = 4*STEP, LAG = 1536, TAPS = LAG+1,
    SPARSE_N = 8192, FIT = 8*STEP, PAST = FIT+STEP, CAP = PAST+STEP,
    PART = FIT/5, ROUNDS = 24, PICKS = 8
};
typedef double complex cpx;
typedef struct { int channel, delay; double value; } tap;
#ifdef ACOUSTIC_DIRECT
typedef struct {
    int active, lag;
    double cross, power;
} direct_path;
#ifdef ACOUSTIC_SHADOW
typedef struct {
    int lag, tail, wins;
#ifdef ACOUSTIC_RELOCK
    int pending;
#endif
    double xx, zz, xz, xy, zy, a, b, benefit;
} shadow_path;
#endif
#endif
typedef struct {
#ifdef ACOUSTIC_DIRECT
    direct_path direct[2];
#ifdef ACOUSTIC_GAP_PAIR
    unsigned quiet_hops;
#ifdef ACOUSTIC_GAP_LEVEL
    double render_power;
#ifdef ACOUSTIC_GAP_ANGLE
    int near_shift, near_verified;
#ifdef ACOUSTIC_GAP_TRACK
    double near_fraction;
#endif
#endif
#endif
#ifdef ACOUSTIC_SHADOW
    int gap_shift;
    double gap_left, gap_right;
#endif
#endif
#ifdef ACOUSTIC_SHADOW
    shadow_path shadow[2];
#endif
    int continuous;
#endif
    int16_t render[CAP], mic[2][CAP];
    int valid, offset, count, use_fir;
#ifdef ACOUSTIC_IDLE
    int seen_render;
#endif
#ifdef ACOUSTIC_ROTATE
    unsigned projection;
#endif
#ifdef ACOUSTIC_REPLAY
    double past_energy[(TAPS+ECHO_HOP-1)/ECHO_HOP];
    int phase, streak;
#ifdef ACOUSTIC_RECENT
    unsigned mismatch_hops;
#endif
#endif
    tap taps[2*PICKS];
    double previous_error, error;
    double fit_power, product;
    echo_stats stats;
} history;

enum {
    BLOCK=2*ECHO_HOP, BANK=(TAPS+ECHO_HOP-1)/ECHO_HOP, RING=2*BANK,
    PART_X=RING*BLOCK, PART_WORK=BANK*BLOCK,
    PART_SCRATCH=2*BLOCK+2*TAPS,
    PART_STORAGE=PART_X+PART_WORK+PART_SCRATCH
};
_Static_assert(PART_STORAGE<3*FIT, "partitioned storage must be smaller");
struct acoustic_echo {
    echo_mode mode;
    history audio;
    cpx roots[FIT/4], radix[SPARSE_N/4];
#ifdef ACOUSTIC_BLOCK_CACHE
    uint16_t order[2*ECHO_HOP];
#ifdef ACOUSTIC_VECTOR
    float bins[4*ECHO_HOP], phase[4*ECHO_HOP];
#endif
#endif
#ifdef ACOUSTIC_CACHE
    uint16_t reverse[SPARSE_N];
#endif
    cpx *x, *work, *scratch;
    double denom[FIT];
    cpx h[TAPS], gradient[TAPS], direction[TAPS];
#ifdef ACOUSTIC_SCHEDULED
    cpx active[TAPS];
#endif
    cpx storage[];
};
_Static_assert(sizeof(acoustic_echo)+3*FIT*sizeof(cpx) <= 1536*1024, "echo memory");
_Static_assert(HISTORY+LAG-1 <= SPARSE_N && HISTORY+LAG <= PAST, "history");
_Static_assert(PART == 2048 && SPARSE_N == 8192, "transform sizes");

static double norm2(cpx x) {
    return creal(x)*creal(x)+cimag(x)*cimag(x);
}

/* Table stores exp(-i*theta) for the first quarter turn only. */
static inline cpx root(const cpx *table, int k, int quarter) {
    cpx z=table[k%quarter];
    switch (k/quarter) {
        case 0: return z;
        case 1: return cimag(z)-I*creal(z);
        case 2: return -z;
        default: return -cimag(z)+I*creal(z);
    }
}

#ifdef ACOUSTIC_VECTOR
/* Convert only at FFT boundaries. First two stages have exact roots
 * 1 and -i and leave four adjacent bins for each NEON load. */
static inline void vector_block(acoustic_echo *s, cpx *x, int n,
                                int zero_tail, int inverse_prefix) {
#ifdef ACOUSTIC_FIXED_FFT
    /* Every call operates on a partition. Expose its power-of-two
     * length here even when the compiler does not inline vector_block. */
    n=BLOCK;
#endif
    float *v=s->bins;
#ifdef ACOUSTIC_PLANAR
    /* Each transform owns n real and n imaginary floats in the existing
     * scratch. Keep the butterfly and twiddle arithmetic identical. */
    float *imag=v+n;
#endif
    for (int i=0; i<n; i+=4) {
        /* Odd bit-reversed inputs belong to the discarded second half. */
        cpx a=x[s->order[i]], b=zero_tail ? 0 : x[s->order[i+1]];
        cpx c=x[s->order[i+2]], d=zero_tail ? 0 : x[s->order[i+3]];
        if (inverse_prefix) {
            a=conj(a); b=conj(b); c=conj(c); d=conj(d);
        }
        cpx u=a+b, w=a-b, y=c+d, z=c-d;
#ifdef ACOUSTIC_PLANAR
        v[i]=creal(u)+creal(y);   imag[i]=cimag(u)+cimag(y);
        v[i+1]=creal(w)+cimag(z); imag[i+1]=cimag(w)-creal(z);
        v[i+2]=creal(u)-creal(y); imag[i+2]=cimag(u)-cimag(y);
        v[i+3]=creal(w)-cimag(z); imag[i+3]=cimag(w)+creal(z);
#else
        v[2*i]=creal(u)+creal(y);       v[2*i+1]=cimag(u)+cimag(y);
        v[2*i+2]=creal(w)+cimag(z);     v[2*i+3]=cimag(w)-creal(z);
        v[2*i+4]=creal(u)-creal(y);     v[2*i+5]=cimag(u)-cimag(y);
        v[2*i+6]=creal(w)-cimag(z);     v[2*i+7]=cimag(w)+creal(z);
#endif
    }
    for (int h=4; h<n; h*=2)
        for (int i=0; i<n; i+=2*h)
            for (int j=0; j<h; j+=4) {
#ifdef ACOUSTIC_PLANAR
                float *p=v+i+j, *q=p+h;
                float32x4x2_t a={{vld1q_f32(p),vld1q_f32(p+n)}};
                float32x4x2_t b={{vld1q_f32(q),vld1q_f32(q+n)}};
                float32x4x2_t t={{vld1q_f32(s->phase+h+j),vld1q_f32(s->phase+n+h+j)}};
#else
                float *p=v+2*(i+j), *q=p+2*h;
                float32x4x2_t a=vld2q_f32(p), b=vld2q_f32(q);
                float32x4x2_t t=vld2q_f32(s->phase+2*(h+j));
#endif
                float32x4_t re=vmlsq_f32(vmulq_f32(b.val[0],t.val[0]),b.val[1],t.val[1]);
                float32x4_t im=vmlaq_f32(vmulq_f32(b.val[1],t.val[0]),b.val[0],t.val[1]);
                b.val[0]=vsubq_f32(a.val[0],re);
                b.val[1]=vsubq_f32(a.val[1],im);
                a.val[0]=vaddq_f32(a.val[0],re);
                a.val[1]=vaddq_f32(a.val[1],im);
#ifdef ACOUSTIC_PLANAR
                vst1q_f32(p,a.val[0]); vst1q_f32(p+n,a.val[1]);
                vst1q_f32(q,b.val[0]); vst1q_f32(q+n,b.val[1]);
#else
                vst2q_f32(p,a);
                vst2q_f32(q,b);
#endif
            }
#ifdef ACOUSTIC_PLANAR
    if (inverse_prefix) {
        for (int i=0; i<n/2; ++i) x[i]=conj(v[i]+I*imag[i])/n;
    } else {
        for (int i=0; i<n; ++i) x[i]=v[i]+I*imag[i];
    }
#else
    if (inverse_prefix) {
        for (int i=0; i<n/2; ++i) x[i]=conj(v[2*i]+I*v[2*i+1])/n;
    } else {
        for (int i=0; i<n; ++i) x[i]=v[2*i]+I*v[2*i+1];
    }
#endif
}
#endif

static void radix2(acoustic_echo *s, cpx *x, int n) {
#ifdef ACOUSTIC_BLOCK_CACHE
    if (n==2*ECHO_HOP && s->mode==ECHO_PARTITIONED) {
#ifdef ACOUSTIC_VECTOR
        vector_block(s,x,n,0,0);
#else
        for (int i=1; i<n; ++i) {
            int j=s->order[i];
            if (i<j) { cpx a=x[i]; x[i]=x[j]; x[j]=a; }
        }
        for (int half=1; half<n; half*=2) {
            const cpx *twiddle=s->h+half;
            for (int i=0; i<n; i+=2*half)
                for (int k=0; k<half; ++k) {
                    cpx a=x[i+k], b=x[i+k+half]*twiddle[k];
                    x[i+k]=a+b;
                    x[i+k+half]=a-b;
                }
        }
#endif
        return;
    }
#endif
#ifdef ACOUSTIC_CACHE
    int shift=0;
    for (int width=n; width<SPARSE_N; width*=2) ++shift;
    for (int i=1; i<n; ++i) {
        int j=s->reverse[i]>>shift;
#else
    for (int i=1, j=0; i<n; ++i) {
        int bit=n/2;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
#endif
        if (i<j) { cpx a=x[i]; x[i]=x[j]; x[j]=a; }
    }
    for (int width=2; width<=n; width*=2) {
        int stride=SPARSE_N/width;
        for (int i=0; i<n; i+=width) {
            for (int k=0; k<width/2; ++k) {
                cpx a=x[i+k], b=x[i+k+width/2]*root(s->radix,k*stride,SPARSE_N/4);
                x[i+k]=a+b;
                x[i+k+width/2]=a-b;
            }
        }
    }
}

/* 10240 = 5 x 2048. The sparse path uses a separate 8192-point FFT. */
static void transform(acoustic_echo *s, cpx *v, int n, int inverse) {
    if (inverse) for (int i=0; i<n; ++i) v[i]=conj(v[i]);
    if (n != FIT) {
        radix2(s,v,n);
    } else {
        for (int j=0; j<5; ++j) {
            cpx *part=s->scratch+j*PART;
            for (int i=0; i<PART; ++i) part[i]=v[5*i+j];
            radix2(s,part,PART);
        }
        for (int k=0; k<FIT; ++k) {
            int i=k%PART;
            cpx sum=s->scratch[i];
            for (int j=1; j<5; ++j) sum+=s->scratch[j*PART+i]*root(s->roots,(j*k)%FIT,FIT/4);
            v[k]=sum;
        }
    }
    if (inverse) for (int i=0; i<n; ++i) v[i]=conj(v[i])/n;
}

static void estimate(acoustic_echo *s) {
    history *a=&s->audio;
    const int16_t *ref=a->render+PAST-HISTORY-LAG;
    const int size=HISTORY-1;
    double energy=0.;
    for (int i=0; i<size+LAG; ++i) {
        double d=ref[i+1]-ref[i];
        s->x[i]=d;
        if (i<size) energy+=d*d;
    }
    s->denom[0]=energy;
    for (int j=1; j<TAPS; ++j) {
        energy+=norm2(s->x[j+size-1])-norm2(s->x[j-1]);
        s->denom[j]=energy;
    }
    if (energy<1e6) return;
    for (int i=size+LAG; i<SPARSE_N; ++i) s->x[i]=0;
    transform(s,s->x,SPARSE_N,0);
    int count=0;
#ifdef ACOUSTIC_PAIR
    /* Correlation conjugates the microphone spectrum. Pack -right
     * so positive imaginary output corresponds to the right channel. */
    const int16_t *l=a->mic[0]+PAST-HISTORY, *r=a->mic[1]+PAST-HISTORY;
    for (int i=0; i<size; ++i)
        s->scratch[i]=(l[i+1]-l[i])-I*(r[i+1]-r[i]);
    int live[2]={1,1};
    for (int step=0; step<PICKS && (live[0] || live[1]); ++step) {
        double total[2]={1.,1.};
        for (int i=0; i<size; ++i) {
            double x=creal(s->scratch[i]), y=cimag(s->scratch[i]);
            total[0]+=x*x;
            total[1]+=y*y;
            s->work[i]=s->scratch[i];
        }
        memset(s->work+size,0,(SPARSE_N-size)*sizeof(cpx));
        transform(s,s->work,SPARSE_N,0);
        for (int i=0; i<SPARSE_N; ++i) s->work[i]=s->x[i]*conj(s->work[i]);
        transform(s,s->work,SPARSE_N,1);
        for (int ch=0; ch<2; ++ch) {
            if (!live[ch]) continue;
            int best=0;
            double score=-1., corr=0.;
            for (int j=0; j<TAPS; ++j) {
                double c=ch ? cimag(s->work[j]) : creal(s->work[j]);
                double value=fabs(c)/sqrt(fmax(1.,s->denom[j])*total[ch]);
                if (value>score) { best=j; score=value; corr=c; }
            }
            if (score<0.12 || s->denom[best]<1e6) { live[ch]=0; continue; }
            double v=fmax(-2.,fmin(2.,corr/s->denom[best]));
            a->taps[count++]=(tap){ch,LAG-best,v};
            cpx weight=ch ? -I*v : v;
            for (int i=0; i<size; ++i)
                s->scratch[i]-=weight*(ref[best+i+1]-ref[best+i]);
        }
    }
#else
    for (int ch=0; ch<2; ++ch) {
        const int16_t *mic=a->mic[ch]+PAST-HISTORY;
        for (int i=0; i<size; ++i) s->scratch[i]=mic[i+1]-mic[i];
        for (int step=0; step<PICKS; ++step) {
            double total=1.;
            for (int i=0; i<size; ++i) {
                s->work[i]=s->scratch[i];
                total+=norm2(s->work[i]);
            }
            for (int i=size; i<SPARSE_N; ++i) s->work[i]=0;
            transform(s,s->work,SPARSE_N,0);
            for (int i=0; i<SPARSE_N; ++i) s->work[i]=s->x[i]*conj(s->work[i]);
            transform(s,s->work,SPARSE_N,1);
            int best=0;
            double score=-1.;
            for (int j=0; j<TAPS; ++j) {
                double value=fabs(creal(s->work[j]))/sqrt(fmax(1.,s->denom[j])*total);
                if (value>score) { best=j; score=value; }
            }
            if (score<0.12 || s->denom[best]<1e6) break;
            double v=fmax(-2.,fmin(2.,creal(s->work[best])/s->denom[best]));
            a->taps[count++]=(tap){ch,LAG-best,v};
            for (int i=0; i<size; ++i) s->scratch[i]-=v*(ref[best+i+1]-ref[best+i]);
        }
    }
#endif
    if (count) {
        a->count=count;
        ++a->stats.sparse_updates;
    }
}

/* The real operator acts on both microphones packed as real and imaginary parts. */
static void adjoint(acoustic_echo *s) {
    for (int i=0; i<LAG; ++i) s->work[i]=0;
    transform(s,s->work,FIT,0);
    for (int i=0; i<FIT; ++i) s->work[i]*=conj(s->x[i]);
    transform(s,s->work,FIT,1);
}

static double dot(const cpx *a, const cpx *b) {
    double sum=0.;
    for (int i=0; i<TAPS; ++i) sum+=creal(a[i])*creal(b[i])+cimag(a[i])*cimag(b[i]);
    return sum;
}

#ifdef ACOUSTIC_COMPACT
enum { SOLVE = 4096 };
_Static_assert(SOLVE > 2*LAG && 2*SOLVE <= FIT && SPARSE_N == 2*SOLVE, "support");

/* For the first TAPS outputs only kernel lags -LAG..LAG contribute.
 * Both power spectra are real and even for the real render signal. */
static void kernel(acoustic_echo *s, double *out) {
    transform(s,s->work,FIT,1);
    memcpy(s->work+SOLVE-LAG,s->work+FIT-LAG,LAG*sizeof(cpx));
    memset(s->work+TAPS,0,(SOLVE-LAG-TAPS)*sizeof(cpx));
    transform(s,s->work,SOLVE,0);
    for (int i=0; i<SOLVE; ++i) out[i]=creal(s->work[i]);
}

static void prepare(acoustic_echo *s, const int16_t *render) {
    for (int i=0; i<FIT; ++i) s->work[i]=1./s->denom[i];
    kernel(s,s->denom);
    for (int i=0; i<FIT; ++i) s->work[i]=norm2(s->x[i]);
    kernel(s,s->denom+SOLVE);
    /* B maps the filter to the discarded prefix of the circular output. */
    for (int i=0; i<LAG; ++i) {
        s->x[i]=render[i];
        s->x[SOLVE-LAG+i]=render[FIT-LAG+i];
    }
    memset(s->x+LAG,0,(SOLVE-2*LAG)*sizeof(cpx));
    transform(s,s->x,SOLVE,0);
}

/* Apply the full Gram matrix minus B* B. Short FFTs are in-place,
 * so scratch can retain the direction spectrum across both transforms. */
static void normal_product(acoustic_echo *s) {
    memcpy(s->scratch,s->direction,sizeof(s->direction));
    memset(s->scratch+TAPS,0,(SOLVE-TAPS)*sizeof(cpx));
    transform(s,s->scratch,SOLVE,0);
    for (int i=0; i<SOLVE; ++i) s->work[i]=s->scratch[i]*s->x[i];
    transform(s,s->work,SOLVE,1);
    memset(s->work+LAG,0,(SOLVE-LAG)*sizeof(cpx));
    transform(s,s->work,SOLVE,0);
    for (int i=0; i<SOLVE; ++i)
        s->work[i]=s->scratch[i]*s->denom[SOLVE+i]-s->work[i]*conj(s->x[i]);
    transform(s,s->work,SOLVE,1);
}

static double precondition(acoustic_echo *s) {
    memcpy(s->work,s->gradient,sizeof(s->gradient));
    memset(s->work+TAPS,0,(SOLVE-TAPS)*sizeof(cpx));
    transform(s,s->work,SOLVE,0);
    for (int i=0; i<SOLVE; ++i) s->work[i]*=s->denom[i];
    transform(s,s->work,SOLVE,1);
    return dot(s->gradient,s->work);
}
#else
static void load_vector(acoustic_echo *s, const cpx *v) {
    memcpy(s->work,v,TAPS*sizeof(*v));
    for (int i=TAPS; i<FIT; ++i) s->work[i]=0;
    transform(s,s->work,FIT,0);
}

static double precondition(acoustic_echo *s) {
    load_vector(s,s->gradient);
    for (int i=0; i<FIT; ++i) s->work[i]/=s->denom[i];
    transform(s,s->work,FIT,1);
    return dot(s->gradient,s->work);
}
#endif

static cpx prediction(const acoustic_echo *s, const cpx *filter, int index) {
    cpx value=0;
    for (int j=0; j<TAPS; ++j) value+=filter[j]*s->audio.render[index-j];
    return value;
}

static void begin_fit(acoustic_echo *s, int start) {
    history *a=&s->audio;
    double mean=0.;
    for (int i=0; i<FIT; ++i) {
        s->x[i]=a->render[start+i];
        mean+=norm2(s->x[i]);
    }
    a->fit_power=mean;
    if (mean==0.) return;
    /* Parseval: mean FFT power equals the sum of time-domain squares. */
    transform(s,s->x,FIT,0);
    for (int i=0; i<FIT; ++i) {
        double total=0.;
        for (int k=-8; k<=8; ++k) total+=norm2(s->x[(i+FIT+k)%FIT]);
        s->denom[i]=total/17.+0.03*mean;
        s->work[i]=a->mic[0][start+i]+I*a->mic[1][start+i];
    }
    adjoint(s);
    memcpy(s->gradient,s->work,sizeof(s->gradient));
#ifdef ACOUSTIC_COMPACT
    prepare(s,a->render+start);
#endif
    memset(s->h,0,sizeof(s->h));
    a->product=precondition(s);
    memcpy(s->direction,s->work,sizeof(s->direction));
}

static void iterate(acoustic_echo *s, int count) {
    double mean=s->audio.fit_power, product=s->audio.product;
    if (mean==0.) return;
    for (int step=0; step<count && product>1e-20; ++step) {
#ifdef ACOUSTIC_COMPACT
        normal_product(s);
#else
        load_vector(s,s->direction);
        for (int i=0; i<FIT; ++i) s->work[i]*=s->x[i];
        transform(s,s->work,FIT,1);
        adjoint(s);
#endif
        for (int i=0; i<TAPS; ++i) s->work[i]+=0.001*mean*s->direction[i];
        double alpha=product/dot(s->direction,s->work);
        for (int i=0; i<TAPS; ++i) {
            s->h[i]+=alpha*s->direction[i];
            s->gradient[i]-=alpha*s->work[i];
        }
        double next=precondition(s);
        for (int i=0; i<TAPS; ++i) s->direction[i]=s->work[i]+(next/product)*s->direction[i];
        product=next;
    }
    s->audio.product=product;
}

static void validate_fit(acoustic_echo *s) {
    history *a=&s->audio;
    if (a->fit_power==0.) return;
    double error=0.;
    for (int i=FIT; i<PAST; ++i)
        error+=norm2(a->mic[0][i]+I*a->mic[1][i]-prediction(s,s->h,i));
    a->use_fir=error<=0.5*a->previous_error;
    if (a->use_fir) ++a->stats.fir_accepted;
    else ++a->stats.fir_rejected;
#ifdef ACOUSTIC_SCHEDULED
    if (a->use_fir) memcpy(s->active,s->h,sizeof(s->active));
#endif
}

/* Overlap-save MDF. x holds a ring of render spectra, work the two
 * packed microphone filters. These buffers are exclusive to this mode. */
#ifdef ACOUSTIC_DIRECT
_Static_assert(2*BLOCK+TAPS<=FIT, "partition time-domain taps");
static cpx *partition_taps(acoustic_echo *s) { return s->scratch+2*BLOCK; }
#ifdef ACOUSTIC_SHADOW
/* Predict from preceding hops only. Evaluate both foregrounds before
 * updating the fit; never feed the selected residual into MDF training. */
static void shadow_step(acoustic_echo *s, int ch, const int16_t *mic, double *out, int train) {
    history *h=&s->audio;
    shadow_path *p=&h->shadow[ch];
    train=train && h->continuous>=LAG;
    int refresh=train && (h->stats.fir_accepted+h->stats.fir_rejected)%8==0;
#ifdef ACOUSTIC_RELOCK
    if (p->pending || (p->wins>0 && fabs(p->b)>0.2*fabs(p->a))) refresh=0;
#endif
    if (refresh) {
        int lag=0, tail=0;
        double main_peak=0, tail_peak=0, sum=0;
        const cpx *t=partition_taps(s);
        for (int j=0; j<TAPS; ++j) {
            double x=fabs(ch ? cimag(t[j]) : creal(t[j]));
            sum+=x*x;
            if (x>main_peak) { main_peak=x; lag=j; }
        }
        for (int j=0; j<TAPS; ++j) {
            double x=fabs(ch ? cimag(t[j]) : creal(t[j]));
            if (abs(j-lag)>8 && x>tail_peak) { tail_peak=x; tail=j; }
        }
#ifdef ACOUSTIC_HOLD
        if (p->wins==2 && p->lag==lag && fabs(p->b)>0.2*fabs(p->a))
            tail=p->tail;
#endif
        if (tail_peak>0 && main_peak*main_peak>=0.05*sum &&
            (p->lag!=lag || p->tail!=tail))
            *p=(shadow_path){.lag=lag,.tail=tail};
    }
    if (p->lag==p->tail) return;
    const int16_t *ref=h->render+ECHO_HOP+LAG;
    double current=0, trial=0, raw=0;
    for (int i=0; i<ECHO_HOP; ++i) {
        double x=ref[i-p->lag], z=ref[i-p->tail], y=mic[i];
        double r=y-p->a*x-p->b*z;
        current+=out[2*i]*out[2*i];
        trial+=r*r;
        raw+=y*y;
        if (train) {
            p->xx+=x*x; p->zz+=z*z; p->xz+=x*z;
            p->xy+=x*y; p->zy+=z*y;
        }
    }
#ifdef ACOUSTIC_PROJECT
    if (p->wins==2 && p->benefit>0 && trial<=2.*raw) {
        double scale=trial>raw ? sqrt(raw/trial)*(1.-1e-12) : 1.;
        for (int i=0; i<ECHO_HOP; ++i)
            out[2*i]=scale*(mic[i]-p->a*ref[i-p->lag]-p->b*ref[i-p->tail]);
    }
#else
    if (p->wins==2 && p->benefit>0 && trial<=raw)
        for (int i=0; i<ECHO_HOP; ++i)
            out[2*i]=mic[i]-p->a*ref[i-p->lag]-p->b*ref[i-p->tail];
#endif
    p->benefit=0.875*p->benefit+fmin(current,raw)-trial;
#ifdef ACOUSTIC_RELOCK
    /* Search once on loss of a validated pair. Curvature deemphasizes
     * periodic speech. A proposal must earn fresh wins on later hops. */
    if (p->benefit>0) p->pending=0;
    else if (p->wins==2 && fabs(p->b)>0.2*fabs(p->a)) p->pending=1;
    if (train && p->pending) {
        p->pending=0;
        double yy=0, best=0;
        int lag=p->lag;
        for (int i=2; i<ECHO_HOP; i+=4) {
            double y=mic[i]-2*mic[i-1]+mic[i-2];
            yy+=y*y;
        }
        for (int j=0; j<TAPS; ++j) {
            const int16_t *src=ref-j;
            double xx=0, xy=0;
            for (int i=2; i<ECHO_HOP; i+=4) {
                double x=src[i]-2*src[i-1]+src[i-2];
                double y=mic[i]-2*mic[i-1]+mic[i-2];
                xx+=x*x;
                xy+=x*y;
            }
            if (xx>0 && xy*xy>best*xx) { best=xy*xy/xx; lag=j; }
        }
        int tail=lag+p->tail-p->lag;
        if (best>0.5*yy && lag!=p->lag && tail>=0 && tail<TAPS) {
            *p=(shadow_path){.lag=lag,.tail=tail};
            return;
        }
    }
#endif
    if (p->benefit<=0) p->wins=0;
    else if (p->wins<2) ++p->wins;
    if (!train) return;
    double det=p->xx*p->zz-p->xz*p->xz;
    if (det>0.01*p->xx*p->zz) {
        double a=(p->xy*p->zz-p->zy*p->xz)/det;
        double b=(p->zy*p->xx-p->xy*p->xz)/det;
        if (fabs(a)<=2 && fabs(b)<=2) { p->a=a; p->b=b; }
    }
}
#endif
/* Test the strongest time-domain tap on a completed block. Its scalar
 * least-squares fit can only affect subsequent output blocks. */
static void direct_validate(acoustic_echo *s, int ch, const int16_t *mic) {
    history *a=&s->audio;
    direct_path *d=&a->direct[ch];
#ifdef ACOUSTIC_CONTINUITY
    if (d->active && a->continuous<d->lag) return;
#endif
    int lag=0;
    double peak=0;
    for (int j=0; j<TAPS; ++j) {
        cpx tap_value=partition_taps(s)[j];
        double v=fabs(ch ? cimag(tap_value) : creal(tap_value));
        if (v>peak) { peak=v; lag=j; }
    }
    const int16_t *ref=a->render+ECHO_HOP+LAG-lag;
    double xx=0, xy=0, yy=0;
    for (int i=0; i<ECHO_HOP; ++i) {
        double x=ref[i], y=mic[i];
        xx+=x*x; xy+=x*y; yy+=y*y;
    }
    if (xx<1e6) return;
    if (yy<1e6 || xy*xy<0.9999*xx*yy || fabs(xy)>2.*xx) {
        *d=(direct_path){0};
        return;
    }
    if (d->lag!=lag || fabs(xy/xx-d->cross/fmax(1.,d->power))>0.001)
        *d=(direct_path){.lag=lag};
    d->cross+=xy;
    d->power+=xx;
    d->active=1;
}
#endif
_Static_assert(BANK*BLOCK<=FIT && 2*BLOCK<=FIT && SPARSE_N%BLOCK==0, "MDF storage");
_Static_assert(RING*BLOCK<=FIT && 2*BLOCK+2*TAPS<=FIT, "partition cache");
static void estimate_block(acoustic_echo *s, int head, double energy, double *gain) {
    cpx *error=s->scratch;
#ifdef ACOUSTIC_WEIGHT
    double peak=0;
    for (int p=0; p<BANK; ++p) {
        double power=0;
        for (int k=0; k<BLOCK; ++k) power+=norm2(s->work[p*BLOCK+k]);
        gain[p]=sqrt(power/BLOCK);
        if (gain[p]>peak) peak=gain[p];
    }
    for (int p=0; p<BANK; ++p) gain[p]=peak>0 ? gain[p]/peak+0.01 : 1.;
#else
    for (int p=0; p<BANK; ++p) gain[p]=1.;
#endif
#ifdef ACOUSTIC_DECAY
    double decay=1.;
    for (int p=0; p<BANK; ++p) {
        gain[p]*=decay;
        decay*=0.75;
    }
#endif
    memset(error,0,BLOCK*sizeof(cpx));
    for (int k=0; k<BLOCK; ++k) s->denom[k]=1.+energy*0.05;
    for (int p=0; p<BANK; ++p) {
        const cpx *x=s->x+((head+RING-p)%RING)*BLOCK;
        double weight=gain[p];
#ifdef ACOUSTIC_TAIL_POWER
        if (p==BANK-1) weight*=(TAPS-p*ECHO_HOP)/(double)ECHO_HOP;
#endif
        for (int k=0; k<BLOCK; ++k) {
            error[k]+=x[k]*s->work[p*BLOCK+k];
            s->denom[k]+=weight*norm2(x[k]);
        }
    }
    transform(s,error,BLOCK,1);
}

static void train_block(acoustic_echo *s, int head, const double *gain,
                        double energy, const double *losses, int moving) {
    (void)moving;
    cpx *error=s->scratch, *delta=error+BLOCK;
    (void)energy;
    (void)losses;
#ifdef ACOUSTIC_SUPPORT
    double threshold[2];
    for (int ch=0; ch<2; ++ch)
        threshold[ch]=3.*sqrt(losses[ch]/(energy*ECHO_HOP));
#endif
    transform(s,error,BLOCK,0);
#ifdef ACOUSTIC_FAST_TRACK
    const double mu=moving ? 2.0 : 1.5;
#elif defined(ACOUSTIC_STEP_HIGH)
    const double mu=1.75;
#elif defined(ACOUSTIC_STEP_UP)
    const double mu=1.5;
#else
    const double mu=1.;
#endif
#ifdef ACOUSTIC_POWER
    double average=0;
    for (int k=0; k<BLOCK; ++k) average+=s->denom[k];
    average/=BLOCK;
    for (int k=0; k<BLOCK; ++k) s->denom[k]=0.5*(average+s->denom[k]);
#endif
#ifdef ACOUSTIC_CONDITION
    /* A colored render can carry almost no excitation in most bins.
     * Bound the inverse gain before time-domain support projection. */
    double peak_power=0.;
    for (int k=0; k<BLOCK; ++k)
        if (s->denom[k]>peak_power) peak_power=s->denom[k];
#ifdef ACOUSTIC_INNOVATION
    /* Mirror bins together: the complex error packs two real channels. */
    for (int k=0; k<BLOCK; ++k) {
        if (s->denom[k]>=peak_power/32.) continue;
        for (int j=0; j<=BLOCK/2; ++j) {
            int mirror=(BLOCK-j)%BLOCK;
            double power=norm2(error[j])+norm2(error[mirror]);
            if (s->denom[j]<power) s->denom[j]=power;
            if (s->denom[mirror]<power) s->denom[mirror]=power;
        }
        break;
    }
#endif
    for (int k=0; k<BLOCK; ++k)
        if (s->denom[k]<peak_power/32.) s->denom[k]=peak_power/32.;
#endif
    for (int k=0; k<BLOCK; ++k) error[k]*=mu/s->denom[k];
#ifdef ACOUSTIC_ROTATE
    int selected=1+(int)(s->audio.projection++%(BANK-2));
#endif
    for (int p=0; p<BANK; ++p) {
        const cpx *x=s->x+((head+RING-p)%RING)*BLOCK;
        for (int k=0; k<BLOCK; ++k) delta[k]=conj(x[k])*error[k];
#ifdef ACOUSTIC_UNIT_UPDATE
        /* Without weighting or decay, estimate_block sets every gain
         * to one. TAIL_POWER affects normalization only. */
        (void)gain;
        const double update_gain=1.;
#else
        const double update_gain=gain[p];
#endif
#if defined(ACOUSTIC_DC_ONLY) && !defined(ACOUSTIC_SUPPORT) && !defined(ACOUSTIC_MOMENTUM)
        if (p==BANK-1) {
            /* Only tap zero survives. Match the inverse FFT sum order. */
            for (int stride=BLOCK/2; stride; stride/=2)
                for (int k=0; k<stride; ++k) delta[k]+=delta[k+stride];
            cpx update=update_gain*delta[0]/BLOCK;
#ifdef ACOUSTIC_DIRECT
            partition_taps(s)[LAG]+=update;
#endif
            for (int k=0; k<BLOCK; ++k) s->work[p*BLOCK+k]+=update;
            continue;
        }
#endif
#ifdef ACOUSTIC_ROTATE
        /* Constrain the accumulated filter, including all deferred
         * gradients. Projecting only the newest delta would leak wrap. */
        cpx *coeff=s->work+p*BLOCK;
        for (int k=0; k<BLOCK; ++k) coeff[k]+=update_gain*delta[k];
        if (p==0 || p==selected) {
            transform(s,coeff,BLOCK,1);
#ifdef ACOUSTIC_DIRECT
            memcpy(partition_taps(s)+p*ECHO_HOP,coeff,ECHO_HOP*sizeof(cpx));
#endif
            memset(coeff+ECHO_HOP,0,ECHO_HOP*sizeof(cpx));
            transform(s,coeff,BLOCK,0);
        }
        continue;
#endif
#ifdef ACOUSTIC_HALF
        vector_block(s,delta,BLOCK,0,1);
#else
        transform(s,delta,BLOCK,1);
#endif
        int keep=p==BANK-1 ? TAPS-p*ECHO_HOP : ECHO_HOP;
#ifdef ACOUSTIC_SUPPORT
        for (int i=0; i<keep; ++i) {
            int j=p*ECHO_HOP+i;
            cpx pending=s->gradient[j]+delta[i];
            double re=creal(pending), im=cimag(pending);
            int l=creal(s->direction[j]) || fabs(re)>threshold[0];
            int r=cimag(s->direction[j]) || fabs(im)>threshold[1];
            s->direction[j]=l+I*r;
            delta[i]=(l ? re : 0)+I*(r ? im : 0);
            s->gradient[j]=pending-delta[i];
        }
#endif
#ifndef ACOUSTIC_HALF
        memset(delta+keep,0,(BLOCK-keep)*sizeof(cpx));
#endif
#ifdef ACOUSTIC_MOMENTUM
        for (int i=0; i<keep; ++i) {
            cpx *last=s->scratch+2*BLOCK+TAPS+p*ECHO_HOP+i;
            delta[i]+=0.15*(*last);
            *last=delta[i];
        }
#endif
#ifdef ACOUSTIC_DIRECT
        for (int i=0; i<keep; ++i) partition_taps(s)[p*ECHO_HOP+i]+=update_gain*delta[i];
#endif
#ifdef ACOUSTIC_HALF
        vector_block(s,delta,BLOCK,1,0);
#else
        transform(s,delta,BLOCK,0);
#endif
        for (int k=0; k<BLOCK; ++k) s->work[p*BLOCK+k]+=update_gain*delta[k];
    }
}

#ifdef ACOUSTIC_GAP_PAIR
#ifdef ACOUSTIC_GAP_ANGLE
#ifdef ACOUSTIC_GAP_TRACK
/* Fit a convex two-sample delay on the same predictable prefix. */
static void gap_fraction(history *a, const double *out, int n) {
    double best=0.04;
    for (int d=-3; d<3; ++d) {
        double total=0., xx=0., xy=0., yy=0.;
        for (int i=4; i<n-3; ++i) {
            double left=out[2*(i-d)], right=out[2*i+1];
            double x=out[2*(i-d-1)]-left, y=right-left;
            total+=right*right;
            xx+=x*x;
            xy+=x*y;
            yy+=y*y;
        }
        if (total<16.*(n-7) || xx<4.*(n-7)) continue;
        double f=xy/xx, error=(yy-f*xy)/total;
        if (f>0.1 && f<0.9 && error<best) {
            a->near_fraction=f;
            a->near_shift=d;
            a->near_verified=1;
            best=error;
        }
    }
}

/* Each aligned pair gives one equation in three left-near samples.
 * Store its RHS in the right lane, iterating only within this hop. */
static void gap_fraction_solve(double *out, int shift, int d, double f,
                               double x, double y, int start, int end) {
    int diff=shift-d;
    double p=x*(1.-f), q=x*f, norm=p*p+q*q+y*y;
    for (int i=start; i<end; ++i)
        out[2*(i+shift)+1]=x*out[2*(i+shift)+1]-y*out[2*i];
    for (int i=0; i<ECHO_HOP; ++i) out[2*i]=0.;
    if (start+diff<1) start=1-diff;
    if (end+diff>ECHO_HOP) end=ECHO_HOP-diff;
    for (int pass=0; pass<12; ++pass) {
        for (int i=start; i<end; ++i) {
            int j=i+diff;
            double r=(out[2*(i+shift)+1]+y*out[2*i]-p*out[2*j]-q*out[2*j-2])/norm;
            out[2*i]-=y*r;
            out[2*j]+=p*r;
            out[2*j-2]+=q*r;
        }
    }
    for (int i=0; i<ECHO_HOP; ++i) {
        int j=i-d;
        out[2*i+1]=(j>=0 && j<ECHO_HOP ? (1.-f)*out[2*j] : 0.)+
                   (j>=1 && j<=ECHO_HOP ? f*out[2*j-2] : 0.);
    }
}

/* After the prefix, align the direct echoes and subtract. For a
 * broadband near source the resulting two copies have opposite signs
 * (equal polarity paths) and separation |echo delay - near delay|. */
static void gap_late_direction(history *a, const double *out, int shift,
                               double x, double y, int start, int end) {
    if (abs(shift)<=3) return;
    double best=0., second=0.;
    int hint=0;
#ifdef ACOUSTIC_GAP_REFRESH
    double scores[7];
#endif
    for (int d=-3; d<=3; ++d) {
        int lag=abs(shift-d);
        double cross=0., power=0.;
        for (int i=start+lag; i<end; ++i) {
            int j=i-lag;
            double u=y*out[2*i]-x*out[2*(i+shift)+1];
            double v=y*out[2*j]-x*out[2*(j+shift)+1];
            cross+=u*v;
            power+=u*u+v*v;
        }
        double score=(x*y>0. ? -2. : 2.)*cross/(power+1.);
#ifdef ACOUSTIC_GAP_REFRESH
        scores[d+3]=score;
#endif
        if (score>best) {
            second=best;
            best=score;
            hint=d;
        } else if (score>second) second=score;
    }
#ifdef ACOUSTIC_GAP_REFRESH
    /* Keep a reliable fractional fit when its dominant tap wins again. */
    if (a->near_verified && a->near_fraction>0. &&
        (hint==a->near_shift || hint==a->near_shift+1)) return;
    if (!a->near_verified && abs(shift)>4) {
        for (int i=0; i<6; ++i) {
            double u=scores[i], v=scores[i+1];
            double other=0.;
            for (int k=0; k<7; ++k)
                if (k!=i && k!=i+1 && scores[k]>other) other=scores[k];
            if (u>other+0.08 && v>other+0.08 &&
                u+v>0.52 && u>0.21 && v>0.21 && fabs(u-v)<0.15) {
                a->near_shift=i-3;
                a->near_fraction=0.5;
                a->near_verified=1;
                return;
            }
        }
    }
#endif
    if (best>0.3 && best-second>0.15) {
#ifdef ACOUSTIC_GAP_REFRESH
        if (a->near_verified && (best<0.38 || best-second<0.25)) return;
        a->near_fraction=0.;
#endif
        a->near_shift=hint;
        a->near_verified=1;
    }
}
#endif
/* In the first missing hop both direct delays still point into known
 * render history for a short prefix. Estimate near delay only there. */
static void gap_direction(history *a, const double *out) {
    const direct_path *l=&a->direct[0], *r=&a->direct[1];
    a->near_shift=0;
    a->near_verified=0;
#ifdef ACOUSTIC_GAP_TRACK
    a->near_fraction=0.;
#endif
    if (!l->active || !r->active || a->continuous<LAG) return;
    int n=l->lag<r->lag ? l->lag : r->lag;
    if (n>ECHO_HOP) n=ECHO_HOP;
    if (n<32) return;
    double best=0., second=0.;
    for (int d=-3; d<=3; ++d) {
        double power=0., cross=0.;
        for (int i=4; i<n-3; ++i) {
            double x=out[2*i]-out[2*i-2];
            double y=out[2*(i+d)+1]-out[2*(i+d)-1];
            power+=x*x+y*y;
            cross+=x*y;
        }
        double score=power>32.*(n-7) ? 2.*cross/power : 0.;
        if (score>best) {
            second=best;
            best=score;
            a->near_shift=d;
        } else if (score>second) second=score;
    }
    a->near_verified=best>0.90 && best-second>0.10;
    if (!a->near_verified) a->near_shift=0;
#ifdef ACOUSTIC_GAP_TRACK
    if (!a->near_verified && abs(r->lag-l->lag)>4) gap_fraction(a,out,n);
#endif
}
#endif
/* A zero render can also mean real silence. Only remove a component
 * matching both previously validated gains and their relative delay.
 * Never feed these estimates back into adaptation. */
static void gap_pair(history *a, double energy, const int16_t *left, const int16_t *right,
                     double *out) {
    if (energy != 0.) {
#ifdef ACOUSTIC_GAP_LEVEL
        if (energy>=1e6)
            a->render_power+=0.125*(energy/ECHO_HOP-a->render_power);
#endif
        unsigned gap=a->quiet_hops;
        a->quiet_hops=0;
        if (!gap || gap>32) return;
    } else {
        if (a->quiet_hops>=32) {
            a->quiet_hops=33;
            return;
        }
        ++a->quiet_hops;
#ifdef ACOUSTIC_GAP_ANGLE
        if (a->quiet_hops==1) gap_direction(a,out);
#endif
    }
    const direct_path *l=&a->direct[0], *r=&a->direct[1];
    int shift=r->lag-l->lag;
    int direct=l->active && r->active;
    double x, y;
    if (direct) {
        x=l->cross/l->power;
        y=r->cross/r->power;
    } else {
#ifdef ACOUSTIC_SHADOW
        if (!a->quiet_hops || !a->gap_shift) return;
        shift=a->gap_shift;
        x=a->gap_left;
        y=a->gap_right;
#else
        return;
#endif
    }
#ifdef ACOUSTIC_GAP_ANGLE
    if (!shift && (!direct || !a->quiet_hops || !a->near_verified)) return;
#else
    if (!shift) return;
#endif
    if (abs(shift)>ECHO_HOP/2 || fabs(x)<0.05 || fabs(y)<0.05) return;
    int start=shift<0 ? -shift : 0, end=shift>0 ? ECHO_HOP-shift : ECHO_HOP;
    double norm=x*x+y*y, mismatch=0., power=0., current=0.;
    for (int i=start; i<end; ++i) {
        double u=out[2*i], v=out[2*(i+shift)+1];
        current+=u*u+v*v;
        if (!direct) { u=left[i]; v=right[i+shift]; }
        double d=y*u-x*v;
        mismatch+=d*d;
        power+=u*u+v*v;
    }
#ifdef ACOUSTIC_GAP_LEVEL
    /* Spatial agreement alone does not distinguish a quieter source
     * at the same direction from continuing playback. */
    if (direct && power<0.02*norm*(end-start)*a->render_power) return;
#endif
    if (power<1e6 || mismatch>norm*current) return;
#ifdef ACOUSTIC_GAP_NEAR
    /* For two direct paths and a centered near signal, the weaker
     * channel equals near + q*(strong - near) at the matching delay.
     * Traverse within this hop in the direction of the stable inverse. */
    int separate=mismatch>norm*(end-start);
#ifdef ACOUSTIC_GAP_TRACK
    /* Switching to pair projection at a quiet tail leaves the two
     * unpaired edges exposed. Keep the conditioned inverse instead. */
    if (shift && fmin(fabs(x),fabs(y))<=0.85*fmax(fabs(x),fabs(y))) separate=1;
#endif
    if (direct && a->quiet_hops && separate &&
        mismatch<0.003*norm*power) {
#ifdef ACOUSTIC_GAP_TRACK
#ifdef ACOUSTIC_GAP_REFRESH
        if (mismatch>norm*(end-start)*16.)
#else
        if (!a->near_verified && mismatch>norm*(end-start)*16.)
#endif
            gap_late_direction(a,out,shift,x,y,start,end);
        if (a->near_fraction>0. && abs(shift)>4) {
            gap_fraction_solve(out,shift,a->near_shift,a->near_fraction,x,y,start,end);
            return;
        }
#endif
        int strong=fabs(x)>fabs(y) ? 0 : 1;
        double q=strong ? x/y : y/x;
#ifdef ACOUSTIC_GAP_ANGLE
        /* A distinct time shift gives a triangular finite-hop solve.
         * Do not carry reconstruction error into the next hop. */
        if (fabs(q)>0.85 && !a->near_verified) return;
#else
        if (fabs(q)>0.85) return;
#endif
        int delta=strong ? -shift : shift;
        int offset=0;
#ifdef ACOUSTIC_GAP_ANGLE
        offset=strong ? -a->near_shift : a->near_shift;
        if (delta==offset) {
            /* Coincident delays require independent gain vectors. */
            if (!delta && a->near_verified && fabs(1.-q)>=0.25) {
                for (int i=0; i<ECHO_HOP; ++i) {
                    double *p=out+2*i;
                    double near=(p[1-strong]-q*p[strong])/(1.-q);
                    p[0]=p[1]=near;
                }
            }
            return;
        }
#endif
        double *u=out+strong, *v=out+1-strong;
        for (int j=0; j<ECHO_HOP; ++j) {
            int i=delta>offset ? j : ECHO_HOP-1-j;
            int prev=i-delta;
            int known=prev+offset;
            if (prev<0 || prev>=ECHO_HOP || known<0 || known>=ECHO_HOP) v[2*i]=0.;
            else v[2*i]-=q*(u[2*prev]-v[2*known]);
        }
#ifdef ACOUSTIC_GAP_ANGLE
        if (fabs(q)>0.85 && !offset) {
            /* Each delayed chain has one unknown boundary value. Its
             * contribution is proportional to 1,q,q²,... . Remove the
             * projection onto that vector to minimize residual energy. */
            for (int j=0; j<abs(delta); ++j) {
                int start=delta>0 ? j : ECHO_HOP-1-j;
                double cross=0., scale=0., weight=1.;
                for (int i=start; i>=0 && i<ECHO_HOP; i+=delta) {
                    cross+=weight*v[2*i];
                    scale+=weight*weight;
                    weight*=q;
                }
                weight=cross/scale;
                for (int i=start; i>=0 && i<ECHO_HOP; i+=delta) {
                    v[2*i]-=weight;
                    weight*=q;
                }
            }
        }
#endif
        for (int i=0; i<ECHO_HOP; ++i) {
            int j=i+offset;
            u[2*i]=j>=0 && j<ECHO_HOP ? v[2*j] : 0.;
        }
        return;
    }
#endif
    if (!shift || mismatch>norm*(end-start)) return;
    for (int i=start; i<end; ++i) {
        double *u=out+2*i, *v=out+2*(i+shift)+1;
        if (!direct) { *u=left[i]; *v=right[i+shift]; }
        double common=(x*(*u)+y*(*v))/norm;
        *u-=x*common;
        *v-=y*common;
    }
}
#endif
static void partitioned(acoustic_echo *s, const int16_t *left, const int16_t *right,
                        const int16_t *render, double *residual) {
    history *a=&s->audio;
    int head=a->offset;
#ifdef ACOUSTIC_IDLE
    /* Only a pristine filter and all-zero ring are safe to bypass. Even
     * one nonzero sample may have a delayed tail, regardless of power. */
    if (!a->seen_render) {
        for (int i=0; i<ECHO_HOP; ++i) {
            if (render[i]) { a->seen_render=1; break; }
        }
        if (!a->seen_render) {
            for (int i=0; i<ECHO_HOP; ++i) {
                residual[2*i]=left[i];
                residual[2*i+1]=right[i];
            }
            a->offset=(head+1)%RING;
#ifdef ACOUSTIC_REPLAY
            a->phase=(a->phase+1)%REPLAY_PERIOD;
#endif
            ++a->stats.fir_rejected;
            return;
        }
    }
#endif
    cpx *current=s->x+head*BLOCK, *error=s->scratch;
    double energy=0;
    for (int i=0; i<ECHO_HOP; ++i) {
        current[i]=a->render[i];
        current[ECHO_HOP+i]=a->render[i]=render[i];
        energy+=(double)render[i]*render[i];
    }
    transform(s,current,BLOCK,0);
#ifdef ACOUSTIC_DIRECT
    int16_t *window=a->render+ECHO_HOP;
    memmove(window,window+ECHO_HOP,LAG*sizeof(*window));
    memcpy(window+LAG,render,ECHO_HOP*sizeof(*render));
#endif
    double gain[BANK];
    estimate_block(s,head,energy,gain);
    a->offset=(head+1)%RING;
    double err=0, mic=0;
    double losses[2]={0,0};
    for (int i=0; i<ECHO_HOP; ++i) {
        cpx e=left[i]+I*right[i]-error[ECHO_HOP+i];
        err+=norm2(e);
#ifdef ACOUSTIC_SUPPORT
        losses[0]+=creal(e)*creal(e);
        losses[1]+=cimag(e)*cimag(e);
#endif
        mic+=(double)left[i]*left[i]+(double)right[i]*right[i];
        residual[2*i]=creal(e);
        residual[2*i+1]=cimag(e);
#ifdef ACOUSTIC_DIRECT
        for (int ch=0; ch<2; ++ch) {
            const direct_path *d=&a->direct[ch];
            if (d->active)
                residual[2*i+ch]=(ch ? right[i] : left[i])-
                    (d->cross/d->power)*window[LAG+i-d->lag];
        }
#endif
        error[i]=0;
        error[ECHO_HOP+i]=e;
    }
#ifdef ACOUSTIC_SHADOW
#ifdef ACOUSTIC_GAP_PAIR
    /* Capture the last verified geometry before missing input can
     * invalidate the shadow confidence. Require both paths to agree. */
    if (energy==0. && !a->quiet_hops) {
        const shadow_path *l=&a->shadow[0], *r=&a->shadow[1];
        a->gap_shift=0;
        if (l->wins==2 && r->wins==2 && r->lag-l->lag==r->tail-l->tail &&
            fabs(l->a*r->b-r->a*l->b)<0.001) {
            a->gap_shift=r->lag-l->lag;
            a->gap_left=l->a;
            a->gap_right=r->a;
        }
    }
#endif
    shadow_step(s,0,left,residual,energy>=1e6);
    shadow_step(s,1,right,residual+1,energy>=1e6);
#endif
#ifdef ACOUSTIC_GAP_PAIR
    gap_pair(a,energy,left,right,residual);
#endif
#ifdef ACOUSTIC_BOUND
    /* Protect only the output. Keep the unmodified prediction error for
     * adaptation so a stale filter can still converge after a path switch. */
    for (int ch=0; ch<2; ++ch) {
        const int16_t *in=ch ? right : left;
        double excess=0;
        for (int i=0; i<ECHO_HOP; ++i) {
            double y=residual[2*i+ch];
            excess+=y*y-(double)in[i]*in[i];
        }
        if (excess>0)
            for (int i=0; i<ECHO_HOP; ++i) residual[2*i+ch]=in[i];
    }
#endif
    int freeze=energy<1e6;
#ifdef ACOUSTIC_DIRECT
    if (!freeze) {
        direct_validate(s,0,left);
        direct_validate(s,1,right);
        if (a->continuous<LAG) a->continuous+=ECHO_HOP;
    } else {
        a->continuous=0;
    }
#endif
#ifdef ACOUSTIC_FREEZE
    /* Keep filtering during near speech. Sustained high mismatch can be
     * a path change, so allow re-adaptation after a bounded hold. */
    if (!freeze && a->valid && a->previous_error<0.03 &&
#ifdef ACOUSTIC_PATH_GUARD
        err<0.75*mic &&
#endif
        err>8.*a->previous_error*(mic+1.) && a->count<20) {
        freeze=1;
        ++a->count;
    }
    if (!freeze) {
        a->previous_error=(err+1.)/(mic+1.);
        a->valid=1;
        a->count=0;
    }
#else
    (void)err;
    (void)mic;
#endif
    /* Continue predicting and checking direct paths on every hop. */
#ifdef ACOUSTIC_TRACK
    if (mic>0 && err<1e-6*mic) freeze=1;
#endif
#ifdef ACOUSTIC_REPLAY
    int slot=head%BANK;
    double past=a->past_energy[slot];
    a->past_energy[slot]=freeze ? 0 : energy;
#ifdef ACOUSTIC_RECENT
    if (freeze) a->mismatch_hops=0;
    else if (err<=0.01*(mic+1.)) {
        if (a->mismatch_hops) --a->mismatch_hops;
    } else if (a->mismatch_hops<4*BANK) ++a->mismatch_hops;
#endif
    if (freeze) a->streak=0;
    else if (a->streak<2*BANK) ++a->streak;
    a->phase=(a->phase+1)%REPLAY_PERIOD;
#endif
#ifdef ACOUSTIC_DIAGNOSTIC_STOP
    /* Offline counterfactual only. Leave prediction and path checks running. */
    if (a->stats.fir_accepted+a->stats.fir_rejected >= ACOUSTIC_DIAGNOSTIC_STOP)
        freeze=1;
#endif
    if (freeze) {
        ++a->stats.fir_rejected;
        return;
    }
    ++a->stats.fir_accepted;
    int moving=0;
#ifdef ACOUSTIC_RECENT
    /* Older examples lag a changing path. Suppress delayed training
     * only under persistent mismatch with broadband excitation. */
#ifdef ACOUSTIC_FAST_TRACK
    if (a->mismatch_hops==4*BANK) {
#else
    if (!a->phase && a->mismatch_hops==4*BANK) {
#endif
        double total=0., peak=0.;
        for (int k=0; k<BLOCK; ++k) {
            total+=s->denom[k];
            if (s->denom[k]>peak) peak=s->denom[k];
        }
        if (peak*BLOCK<6.*total) {
            past=0.;
            moving=1;
        }
    }
#endif
    train_block(s,head,gain,energy,losses,moving);
#ifdef ACOUSTIC_REPLAY
    int16_t *ml=a->mic[0]+slot*ECHO_HOP, *mr=a->mic[1]+slot*ECHO_HOP;
    if (!a->phase && a->streak>BANK && past>0) {
        int old=(head+BANK)%RING;
        estimate_block(s,old,past,gain);
        losses[0]=losses[1]=0;
        for (int i=0; i<ECHO_HOP; ++i) {
            cpx e=ml[i]+I*mr[i]-error[ECHO_HOP+i];
            error[i]=0;
            error[ECHO_HOP+i]=e;
            losses[0]+=creal(e)*creal(e);
            losses[1]+=cimag(e)*cimag(e);
        }
        train_block(s,old,gain,past,losses,0);
    }
    memcpy(ml,left,ECHO_HOP*sizeof(*left));
    memcpy(mr,right,ECHO_HOP*sizeof(*right));
#endif
}

acoustic_echo *echo_create(echo_mode mode) {
    if (mode!=ECHO_SPARSE && mode!=ECHO_CORRECTED && mode!=ECHO_PARTITIONED) return NULL;
    acoustic_echo *s=calloc(1,echo_mode_bytes(mode));
    if (!s) return NULL;
    s->mode=mode;
    s->x=s->storage;
    s->work=s->x+(mode==ECHO_PARTITIONED ? PART_X : FIT);
    s->scratch=s->work+(mode==ECHO_PARTITIONED ? PART_WORK : FIT);
#ifdef ACOUSTIC_CACHE
    for (int i=1; i<SPARSE_N; ++i)
        s->reverse[i]=(s->reverse[i/2]>>1) | ((i&1)*(SPARSE_N/2));
#endif
    const double tau=6.283185307179586;
    for (int i=0; i<FIT/4; ++i) s->roots[i]=cexp(-I*tau*i/FIT);
    for (int i=0; i<SPARSE_N/4; ++i) s->radix[i]=cexp(-I*tau*i/SPARSE_N);
#ifdef ACOUSTIC_BLOCK_CACHE
    if (mode==ECHO_PARTITIONED) {
        _Static_assert((int)TAPS>=(int)BLOCK, "twiddle cache");
        for (int i=1; i<BLOCK; ++i)
            s->order[i]=(s->order[i/2]>>1) | ((i&1)*(BLOCK/2));
        /* This mode never needs the batch solution buffer. */
        for (int half=1; half<BLOCK; half*=2)
            for (int k=0; k<half; ++k)
                s->h[half+k]=root(s->radix,k*(SPARSE_N/(2*half)),SPARSE_N/4);
#ifdef ACOUSTIC_VECTOR
        for (int i=1; i<BLOCK; ++i) {
#ifdef ACOUSTIC_PLANAR
            s->phase[i]=creal(s->h[i]);
            s->phase[BLOCK+i]=cimag(s->h[i]);
#else
            s->phase[2*i]=creal(s->h[i]);
            s->phase[2*i+1]=cimag(s->h[i]);
#endif
        }
#endif
    }
#endif
    return s;
}

void echo_destroy(acoustic_echo *s) { free(s); }
size_t echo_mode_bytes(echo_mode mode) {
    if (mode!=ECHO_SPARSE && mode!=ECHO_CORRECTED && mode!=ECHO_PARTITIONED) return 0;
    return sizeof(acoustic_echo)+(mode==ECHO_PARTITIONED ? PART_STORAGE : 3*FIT)*sizeof(cpx);
}
size_t echo_state_bytes(void) { return echo_mode_bytes(ECHO_CORRECTED); }
int echo_reset(acoustic_echo *s) {
    if (!s) return -1;
    memset(&s->audio,0,sizeof(s->audio));
    if (s->mode==ECHO_PARTITIONED) {
        memset(s->storage,0,PART_STORAGE*sizeof(cpx));
        memset(s->gradient,0,sizeof(s->gradient));
        memset(s->direction,0,sizeof(s->direction));
    }
    return 0;
}
int echo_get_stats(const acoustic_echo *s, echo_stats *stats) {
    if (!s || !stats) return -1;
    *stats=s->audio.stats;
    return 0;
}

int echo_process(acoustic_echo *s, const int16_t *left, const int16_t *right,
                 const int16_t *render, size_t frames, double *residual) {
    if (!s || !left || !right || !render || !residual || frames!=ECHO_HOP) return -1;
    const int16_t *inputs[]={left,right,render};
    for (int j=0; j<3; ++j) {
        uintptr_t x=(uintptr_t)inputs[j], y=(uintptr_t)residual;
        if (x<=y ? y-x<frames*sizeof(int16_t) : x-y<2*frames*sizeof(double)) return -1;
    }
    if (s->mode==ECHO_PARTITIONED) {
        partitioned(s,left,right,render,residual);
        return 0;
    }
    history *a=&s->audio;
    if (!a->offset) {
        a->use_fir=0;
        if (a->valid>=HISTORY+LAG) estimate(s);
        if (s->mode==ECHO_CORRECTED) {
#ifdef ACOUSTIC_SCHEDULED
            /* Finish the previous candidate before starting the next window.
             * estimate() shares FFT scratch, never the saved coefficients. */
            if (a->valid==PAST) validate_fit(s);
            if (a->valid>=FIT) begin_fit(s,STEP);
#else
            if (a->valid==PAST) {
                begin_fit(s,0);
                iterate(s,ROUNDS);
                validate_fit(s);
            }
#endif
        }
    }
#ifdef ACOUSTIC_SCHEDULED
    if (a->valid>=FIT && s->mode==ECHO_CORRECTED)
#ifdef ACOUSTIC_BALANCE
        iterate(s,a->offset ? ROUNDS/4 : 0);
#else
        iterate(s,a->offset ? 5 : ROUNDS-4*5);
#endif
#endif
    int start=PAST+a->offset;
    for (int i=0; i<ECHO_HOP; ++i) {
        int t=start+i;
        a->render[t]=render[i];
        a->mic[0][t]=left[i];
        a->mic[1][t]=right[i];
        double raw[2]={left[i],right[i]};
        for (int j=0; j<a->count; ++j) {
            tap p=a->taps[j];
            raw[p.channel]-=p.value*a->render[t-p.delay];
        }
        a->error+=raw[0]*raw[0]+raw[1]*raw[1];
        if (a->use_fir) {
#ifdef ACOUSTIC_SCHEDULED
            cpx v=prediction(s,s->active,t);
#else
            cpx v=prediction(s,s->h,t);
#endif
            raw[0]=left[i]-creal(v);
            raw[1]=right[i]-cimag(v);
        }
        residual[2*i]=raw[0];
        residual[2*i+1]=raw[1];
    }
    a->offset+=ECHO_HOP;
    if (a->offset==STEP) {
        for (int ch=0; ch<2; ++ch)
            memmove(a->mic[ch],a->mic[ch]+STEP,PAST*sizeof(int16_t));
        memmove(a->render,a->render+STEP,PAST*sizeof(int16_t));
        if (a->valid<PAST) a->valid+=STEP;
        a->offset=0;
        a->previous_error=a->error;
        a->error=0.;
    }
    return 0;
}
