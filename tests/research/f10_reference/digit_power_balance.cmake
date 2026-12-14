cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_spatial_quarter.cmake")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "static void process_bins(f10_spatial_t *s) {" [=[
static double balanced_delta(double gain, double coherence, double average) {
    const double power_gain = gain*gain;
    return sqrt(power_gain*(1.+(1.-power_gain)*.5*(coherence-average)))-1.;
}

static void process_bins(f10_spatial_t *s) {
    double coherent_power = 0., mid_power = 0.;
    float coherence[48];]=] src "${src}")
string(REPLACE "const float v = .5f*(p+power(y));" [=[const float v = .5f*(p+power(y));
            const double den = (double)x.re*x.re+(double)x.im*x.im+
                               (double)y.re*y.re+(double)y.im*y.im;
            coherence[j] = den > 0 ? (float)(2.*((double)x.re*y.re+(double)x.im*y.im)/den) : 0.f;
            mid_power += p;
            coherent_power += (double)p*coherence[j];]=] src "${src}")
string(REPLACE "s->data[k].re *= delta;" [=[const float shaped = (float)balanced_delta(1.+delta, coherence[k-20],
                                  mid_power > 0 ? coherent_power/mid_power : 0.);
            s->data[k].re *= shaped;]=] src "${src}")
string(REPLACE "s->data[k].im *= delta;" "s->data[k].im *= shaped;" src "${src}")
if(NOT src MATCHES "coherence\\[j\\] =" OR NOT src MATCHES "im \\*= shaped")
    message(FATAL_ERROR "Missing midband shaping")
endif()
file(WRITE "${OUT}/spatial.c" "${src}")
