cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_mid_center_peak.cmake")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "double cross = 0., both = 0.;" "double cross = 0., both = 0., hc = 0., hp = 0.;" src "${src}")
string(REPLACE "s->data[k] = x;" [=[s->data[k] = x;
        if (k >= 68) {
            hc += (double)x.re*y.re+(double)x.im*y.im;
            hp += .5*((double)p+power(y));
        }]=] src "${src}")
string(REPLACE "const float delta = (float)(fmax(common," [=[trace[0] = low_sum > 0 ? low_cross/low_sum : 0;
    trace[1] = both > 0 ? cross/both : 0;
    trace[2] = hp > 0 ? hc/hp : 0;
    trace[3] = both/fmax(hp, 1e-15);
    trace[4] = fmax(0., common-fmax(.5, (total-noise)/fmax(total, 1e-15)));
    const float delta = (float)(fmax(common,]=] src "${src}")
file(WRITE "${OUT}/spatial.c" "static double trace[5];\n${src}")
file(READ "${OUT}/follow_probe.c" probe)
string(REPLACE "out[160] = (float)vote;" [=[out[160] = (float)vote;
        if (vote) trace[4] = 0.;
        if (fwrite(trace, sizeof(double), 5, stdout) != 5) return 14;]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
