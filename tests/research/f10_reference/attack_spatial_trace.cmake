cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/release_attack_guard.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "    const int confirm = f->pending;" [=[
    spatial_values[0] = f->peak[pos];
    spatial_values[1] = curve[2]/fmax(energy, 1e-15);
    spatial_values[2] = n >= 11 ? f->peak[pos] -
        ((recent - f->peak[pos]) + f->peak[(pos+101-10)%101])/10. : 0.;
    const int confirm = f->pending;]=] stream "${stream}")
file(WRITE "${OUT}/follow_stream.c" "static double spatial_values[3];\n${stream}")
file(READ "${OUT}/follow_probe.c" probe)
string(REPLACE "!= 161) return 14;" [=[!= 161) return 14;
        if (fwrite(spatial_values, sizeof(double), 3, stdout) != 3) return 28;]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
