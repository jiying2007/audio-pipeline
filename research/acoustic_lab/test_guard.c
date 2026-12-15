#include "acoustic_guard.h"
#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "failed line %d\n", __LINE__); return 1; } } while (0)

int main(void) {
    int16_t x[ACOUSTIC_HOP+1], zero[ACOUSTIC_HOP] = {0}, a[ACOUSTIC_HOP], b[ACOUSTIC_HOP];
    const int16_t *left = EXPECT_SPATIAL ? x : NULL;
    const int16_t *right = EXPECT_SPATIAL ? zero : NULL;
    acoustic_guard *first = acoustic_create(), *second = acoustic_create();
    CHECK(first && second && first != second && acoustic_state_bytes() <= 48*1024);
    CHECK(acoustic_spatial_enabled() == (EXPECT_SPATIAL));
    CHECK(acoustic_reset(NULL) == -1);
    CHECK(acoustic_process(first, x, zero, left, right, x+1, ACOUSTIC_HOP) == -1);
    CHECK(acoustic_process(first, x, zero, left, right, a, ACOUSTIC_HOP-1) == -1);
    CHECK(acoustic_process(first, x, zero, left, right, a, ACOUSTIC_HOP+1) == -1);
    CHECK(acoustic_process(first, x, zero, x, NULL, a, ACOUSTIC_HOP) == -1);
    CHECK(acoustic_process(first, NULL, zero, left, right, a, ACOUSTIC_HOP) == -1);
    for (int j = 0; j < 96; ++j) {
        for (int i = 0; i < ACOUSTIC_HOP; ++i) x[i] = (int16_t)((i*127+j*23)%1973-950);
        CHECK(acoustic_process(first, x, zero, left, right, a, ACOUSTIC_HOP) == 0);
        CHECK(acoustic_process(second, zero, zero, EXPECT_SPATIAL ? zero : NULL, right, b, ACOUSTIC_HOP) == 0);
        CHECK(memcmp(b, zero, sizeof(b)) == 0);
        if (!j) CHECK(memcmp(a, zero, sizeof(a)) == 0);
        if (j == 1) CHECK(memcmp(a, zero, sizeof(a)) != 0);
    }
    CHECK(acoustic_reset(first) == 0);
    acoustic_destroy(second);
    second = acoustic_create();
    CHECK(second);
    for (int j = 0; j < 70; ++j) {
        CHECK(acoustic_process(first, x, zero, left, right, a, ACOUSTIC_HOP) == 0);
        CHECK(acoustic_process(second, x, zero, left, right, b, ACOUSTIC_HOP) == 0);
        CHECK(memcmp(a, b, sizeof(b)) == 0);
    }
    acoustic_destroy(first);
    acoustic_destroy(second);
    acoustic_destroy(NULL);
    return 0;
}
