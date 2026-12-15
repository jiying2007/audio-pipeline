#include "f10_guard.h"
#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "failed line %d\n", __LINE__); return 1; } } while (0)

int main(void) {
    int16_t x[F10_HOP+1], zero[F10_HOP] = {0}, a[F10_HOP], b[F10_HOP];
    const int16_t *left = MODE == 537 ? x : NULL;
    const int16_t *right = MODE == 537 ? zero : NULL;
    f10_guard *first = f10_create(), *second = f10_create();
    CHECK(first && second && first != second && f10_state_bytes() <= 48*1024);
    CHECK(f10_spatial_enabled() == (MODE == 537));
    CHECK(f10_reset(NULL) == -1);
    CHECK(f10_process(first, x, zero, left, right, x+1, F10_HOP) == -1);
    CHECK(f10_process(first, x, zero, left, right, a, F10_HOP-1) == -1);
    CHECK(f10_process(first, x, zero, left, right, a, F10_HOP+1) == -1);
    CHECK(f10_process(first, x, zero, x, NULL, a, F10_HOP) == -1);
    CHECK(f10_process(first, NULL, zero, left, right, a, F10_HOP) == -1);
    for (int j = 0; j < 96; ++j) {
        for (int i = 0; i < F10_HOP; ++i) x[i] = (int16_t)((i*127+j*23)%1973-950);
        CHECK(f10_process(first, x, zero, left, right, a, F10_HOP) == 0);
        CHECK(f10_process(second, zero, zero, MODE == 537 ? zero : NULL, right, b, F10_HOP) == 0);
        CHECK(memcmp(b, zero, sizeof(b)) == 0);
        if (!j) CHECK(memcmp(a, zero, sizeof(a)) == 0);
        if (j == 1) CHECK(memcmp(a, zero, sizeof(a)) != 0);
    }
    CHECK(f10_reset(first) == 0);
    f10_destroy(second);
    second = f10_create();
    CHECK(second);
    for (int j = 0; j < 70; ++j) {
        CHECK(f10_process(first, x, zero, left, right, a, F10_HOP) == 0);
        CHECK(f10_process(second, x, zero, left, right, b, F10_HOP) == 0);
        CHECK(memcmp(a, b, sizeof(b)) == 0);
    }
    f10_destroy(first);
    f10_destroy(second);
    f10_destroy(NULL);
    return 0;
}
