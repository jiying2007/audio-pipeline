#include "spatial.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

static f10_spatial_t stream, other, reference;

static int self_test(void) {
#ifdef F10_PACKED_POWER
    /* Halfway at an even and odd mantissa, exponent carry, tiny and large powers. */
#ifdef F10_CENTER_POWER
    const uint32_t inputs[] = {0, 1, 129, 0x3f800080, 0xbf800180, 0x3fffffff, 0x7f7fffff};
    const uint32_t expected[] = {0, 0, 256, 0x3f800000, 0xbf800200, 0x40000000, 0x7f7fff00};
#else
    const uint32_t inputs[] = {0, 1, 65, 0x3f800040, 0x3f8000c0, 0x3fffffff, 0x7f7fffff};
    const uint32_t expected[] = {0, 0, 128, 0x3f800000, 0x3f800100, 0x40000000, 0x7f7fff80};
#endif
    for (unsigned i = 0; i < sizeof(inputs)/sizeof(*inputs); ++i) {
        float x;
        uint32_t bits;
        memcpy(&x, &inputs[i], sizeof(x));
        x = unpack_power(pack_power(x));
        memcpy(&bits, &x, sizeof(bits));
        if (bits != expected[i]) return 19;
    }
#endif
    float quiet[161] = {0}, hop[320] = {0}, a[160], b[160];
    if (f10_spatial_init(&stream, quiet) || f10_spatial_init(&other, quiet)) return 10;
    quiet[9] = NAN;
    if (!f10_spatial_init(&other, quiet)) return 11;
    quiet[9] = 0;
    for (int j = 0; j < 210; ++j) {
        for (int i = 0; i < 320; ++i) hop[i] = (float)((i*73+j*11)%801-400);
        if (f10_spatial_process(&stream, hop, 1, a)) return 12;
        hop[1] += 100;
        if (f10_spatial_process(&other, hop, j%2, b)) return 13;
        hop[1] -= 100;
        if (j == 0 && f10_spatial_init(&reference, quiet)) return 14;
        if (f10_spatial_process(&reference, hop, 1, b) || memcmp(a,b,sizeof(a))) return 15;
    }
    if (stream.count != 101 || stream.pos != 8) return 16;
    hop[100] = INFINITY;
    if (!f10_spatial_process(&stream, hop, 1, a) || memcmp(&stream,&reference,sizeof(stream))) return 17;
    if (f10_spatial_init(&stream, quiet) || f10_spatial_init(&reference, quiet) ||
        memcmp(&stream,&reference,sizeof(stream))) return 18;
    printf("%zu\n", sizeof(stream));
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--self-test")) return self_test();
    if (argc != 1) return 1;
    float quiet[161], hop[320], out[160];
    if (fread(quiet, 1, sizeof(quiet), stdin) != sizeof(quiet) ||
        f10_spatial_init(&stream, quiet)) return 2;
    int seen = 0, flag;
    while ((flag = fgetc(stdin)) != EOF) {
        if (fread(hop, 1, sizeof(hop), stdin) != sizeof(hop)) return 3;
        if (f10_spatial_process(&stream, hop, flag, out)) return 4;
        if (!flag && (stream.count || stream.pos)) return 5;
        if (fwrite(out, 1, sizeof(out), stdout) != sizeof(out)) return 6;
        seen = 1;
    }
    return !seen || ferror(stdin) || fflush(stdout) ? 7 : 0;
}
