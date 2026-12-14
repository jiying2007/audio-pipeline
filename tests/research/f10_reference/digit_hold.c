/* One packed byte per hop. A new process starts a new stream. */
#include <stdio.h>
int main(void)
{
    unsigned support = 0, edge = 0;
    int bits;
    while ((bits = getchar()) != EOF) {
        if (bits > 63) return 2;
        const int mask = bits & 1, primary = bits & (2 | 8);
        if (!mask) {
            support = edge = 0;
        } else {
            if (bits & 4) {
                const unsigned hold = primary ? 18 : 20;
                if (hold > support) support = hold;
            }
            if (bits & 8) edge = 20;
        }
        const int release = mask && (support || edge || primary || (bits & 48));
        if (putchar(release) == EOF) return 3;
        if (support) --support;
        if (edge) --edge;
    }
    return ferror(stdin) || fflush(stdout);
}
