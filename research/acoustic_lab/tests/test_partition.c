#include "acoustic_echo.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"failed line %d\n",__LINE__); return 1; } } while(0)
enum { H=ECHO_HOP, N=80 };
int main(void) {
    CHECK(!echo_mode_bytes((echo_mode)-1));
    CHECK(echo_mode_bytes(ECHO_PARTITIONED)>0);
    CHECK(echo_mode_bytes(ECHO_PARTITIONED)<echo_state_bytes());
    CHECK(echo_mode_bytes(ECHO_CORRECTED)==echo_state_bytes());
    CHECK(echo_mode_bytes(ECHO_SPARSE)==echo_state_bytes());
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
#ifdef TEST_ECHO_BOUND
        /* Removing only one path must not inject its old estimate into
         * a silent channel, even while the other channel still has echo. */
        CHECK(!echo_process(s,zero,r,ref,H,out));
        double output_energy=0, input_energy=0;
        for (int i=0; i<H; ++i) {
            CHECK(out[2*i]==0.);
            output_energy+=out[2*i+1]*out[2*i+1];
            input_energy+=(double)r[i]*r[i];
        }
        CHECK(output_energy<=input_energy);
#endif
        CHECK(!echo_reset(s));
        CHECK(!echo_process(s,l,r,zero,H,out));
        for (int i=0; i<H; ++i) CHECK(out[2*i]==l[i] && out[2*i+1]==r[i]);
        CHECK(!echo_get_stats(s,&stats) && !stats.fir_accepted && stats.fir_rejected==1);
    }
#ifdef TEST_RELOCK
    /* Two reflections shift together. Check the per-channel energy bound
     * during the switch and the residual after two fresh validations. */
    static int16_t colored[98*H];
    unsigned rng=731;
    int history[10]={0}, sum=0;
    CHECK(!echo_reset(s));
    for (int j=0;j<98;++j) {
        int delay=j<90 ? 173 : 266;
        for (int i=0;i<H;++i) {
            int t=j*H+i, u=t-delay;
            rng=1664525u*rng+1013904223u;
            sum-=history[t%10];
            history[t%10]=(int)(rng>>18)-8192;
            sum+=history[t%10];
            colored[t]=sum/5;
            l[i]=((u>=0 ? 3*colored[u] : 0)+(u>=329 ? colored[u-329] : 0))/6;
            r[i]=((u>0 ? 3*colored[u-1] : 0)+(u>329 ? colored[u-330] : 0))/6;
        }
        CHECK(!echo_process(s,l,r,colored+j*H,H,out));
        for (int ch=0;ch<2;++ch) {
            double raw=0, residual=0;
            for (int i=0;i<H;++i) {
                double x=ch ? r[i] : l[i], y=out[2*i+ch];
                raw+=x*x;
                residual+=y*y;
            }
            CHECK(residual<=raw*(1.+1e-12));
            if (j>=94) CHECK(residual<raw*0.001);
        }
    }
#endif
#ifdef TEST_GAP_PAIR
    /* A centered near source must not follow the previous echo direction.
     * A long silent render must retire the paired projection. */
    CHECK(!echo_reset(s));
    static int16_t source[104*H];
    unsigned random_state=1091;
    for (int j=0;j<104;++j) {
        double raw=0, remaining=0;
        for (int i=0;i<H;++i) {
            int t=j*H+i;
            random_state=1664525u*random_state+1013904223u;
            source[t]=(int)(random_state>>18)-8192;
            l[i]=t<45 ? 0 : source[t-45]/2;
            r[i]=t<52 ? 0 : source[t-52]/3;
            if (j==70) l[i]=r[i]=source[t]/8;
#ifdef TEST_GAP_NEAR
            if (j==72) {
                l[i]/=16;
                r[i]/=16;
            }
            if (j==74) {
                l[i]+=source[t]/256;
                r[i]+=source[t]/256;
            }
#endif
            raw+=(double)l[i]*l[i]+(double)r[i]*r[i];
        }
        CHECK(!echo_process(s,l,r,j<64 ? source+j*H : zero,H,out));
        for (int i=0;i<2*H;++i) remaining+=out[i]*out[i];
        if (j==68) CHECK(remaining<0.1*raw);
        if (j==70 || j==100) CHECK(remaining>0.99*raw);
#ifdef TEST_GAP_NEAR
        if (j==72) CHECK(remaining>0.99*raw);
        if (j==74) {
            double diff=0, near=0;
            for (int i=0;i<H;++i) {
                double y=source[j*H+i]/256;
                near+=y*y;
                for (int ch=0;ch<2;++ch) {
                    double e=out[2*i+ch]-y;
                    diff+=e*e;
                }
            }
            CHECK(diff<0.3*near);
        }
#endif
    }
#endif
#ifdef TEST_GAP_ANGLE
    /* Exercise a signed near delay, nearly equal gains and coincident
     * direct delays. Reset between changes in source geometry. */
    for (int scene=0;scene<4;++scene) {
        CHECK(!echo_reset(s));
        int dl=65, dr=scene>=2 ? dl : 76, offset=scene==0 ? -2 : 0;
        double gain=scene==1 ? 0.68 : scene==3 ? 0.7 : 0.44;
        double near_power=0., error=0., output=0.;
        for (int j=0;j<80;++j) {
            for (int i=0;i<H;++i) {
                int t=j*H+i;
                l[i]=t>=dl ? (int16_t)lrint(0.7*source[t-dl]) : 0;
                r[i]=t>=dr ? (int16_t)lrint(gain*source[t-dr]) : 0;
                if (j>=64) {
                    l[i]+=source[t]/200;
                    r[i]+=source[t-offset]/200;
                }
            }
            CHECK(!echo_process(s,l,r,j<64 ? source+j*H : zero,H,out));
            if (j<64) continue;
            for (int i=0;i<2*H;++i) {
                double y=source[j*H+i/2-(i%2)*offset]/200;
                near_power+=y*y;
                error+=(out[i]-y)*(out[i]-y);
                output+=out[i]*out[i];
            }
        }
        if (scene<3) CHECK(error<0.2*near_power);
        /* Identical delays and gains give no separable information. */
        else CHECK(output>near_power);
    }
#endif
#ifdef TEST_GAP_TRACK
    /* Delayed onset and fractional arrival, with quiet tail. */
    int scenes=2;
#ifdef TEST_GAP_REFRESH
    scenes+=2;
#endif
    for (int scene=0; scene<scenes; ++scene) {
        int late=scene==1 || scene==2;
        CHECK(!echo_reset(s));
        double error=0., energy=0.;
        for (int j=0; j<80; ++j) {
            int16_t target[2*H]={0};
            for (int i=0; i<H; ++i) {
                int t=j*H+i;
                if (j>=64+2*late && j<77) {
                    target[2*i]=source[t]/200;
                    target[2*i+1]=scene==3 ? source[t+(j<71 ? -1 : 2)]/200 :
                        scene==1 ? source[t-1]/200 :
                        (source[t]+source[t-1])/400;
                }
                l[i]=(t<56 ? 0 : (int)lrint(0.7*source[t-56]))+target[2*i];
                r[i]=(t<72 ? 0 : (int)lrint(0.45*source[t-72]))+target[2*i+1];
            }
            CHECK(!echo_process(s,l,r,j<64 ? source+j*H : zero,H,out));
            if (j<64) continue;
            for (int i=0; i<2*H; ++i) {
                double diff=out[i]-target[i];
                error+=diff*diff;
                energy+=(double)target[i]*target[i];
            }
        }
        CHECK(error<0.2*energy);
    }
#endif
    echo_destroy(s);
    return 0;
}
