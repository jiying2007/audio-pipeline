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
            edge = 0;
        } else {
            if ((bits & 4) && primary) support = 18;
            if (bits & 8) edge = 20;
        }
        const int release = mask && (support || edge || primary || (bits & 52));
        if (putchar(release) == EOF) return 3;
        if (support) --support;
        if (edge) --edge;
    }
    return ferror(stdin) || fflush(stdout);
}
