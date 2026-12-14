#include <stdio.h>
#include "release_timer.h"

int main(void) {
    f10_release_timer timer = {0}, other = {7};
    if (f10_release_step(NULL, 0, 0, 0) != -1) return 1;
    for (unsigned age = 0; age < 20; ++age) {
        for (unsigned code = 0; code < 12; ++code) {
            timer.remaining = age;
            unsigned mask = code >> 2, original = (code >> 1) & 1, support = code & 1;
            int result = f10_release_step(&timer, mask, original, support);
            unsigned expected = mask && !original && support ? 19 : age ? age-1 : 0;
            if (mask && original && expected < 17) expected = 17;
            if (result != (int)(mask && (age || original || support)) ||
                timer.remaining != expected || other.remaining != 7) return 2;
        }
    }
    if (f10_release_step(&other, 3, 1, 1) != -1 ||
        f10_release_step(&other, 1, 2, 0) != -1 ||
        f10_release_step(&other, 1, 0, 2) != -1 || other.remaining != 7) return 3;
    timer.remaining = 20;
    if (f10_release_step(&timer, 0, 0, 0) != -1 || timer.remaining != 20) return 4;
    f10_release_reset(&timer);
    int code;
    while ((code = getchar()) != EOF) {
        if (code == 255) {
            f10_release_reset(&timer);
            continue;
        }
        int result = f10_release_step(&timer, (unsigned)code >> 2, (code >> 1) & 1, code & 1);
        if (result < 0 || putchar(result) == EOF || putchar(timer.remaining) == EOF) return 5;
    }
    return ferror(stdin) || fflush(stdout) ? 6 : 0;
}
