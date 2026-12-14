#include <stdio.h>
#include "release_previous.h"

int main(void) {
    f10_previous state = {{7}, 1};
    if (f10_previous_step(NULL, 0, 0) != -1 ||
        f10_previous_step(&state, 3, 2) != -1 ||
        f10_previous_step(&state, 0, 4) != -1 ||
        state.timer.remaining != 7 || state.previous != 1) return 1;
    state.previous = 3;
    if (f10_previous_step(&state, 1, 1) != -1) return 2;
    state = (f10_previous){0};
    int code;
    while ((code = getchar()) != EOF) {
        if (code == 255) {
            state = (f10_previous){0};
            continue;
        }
        int out = f10_previous_step(&state, (unsigned)code >> 2, code & 3);
        if (out < 0 || putchar(out) == EOF || putchar(state.timer.remaining) == EOF) return 3;
    }
    return ferror(stdin) || fflush(stdout) ? 4 : 0;
}
