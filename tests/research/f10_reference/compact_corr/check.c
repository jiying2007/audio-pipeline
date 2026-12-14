#include <assert.h>
enum { WINDOW = 1600, LAGS = 320 };
#include "corr48.h"

int main(void) {
    corr48 c = {0};
    const int64_t full = (int64_t)WINDOW << 30;
    const int64_t limit = INT64_C(1) << 47;
    const int64_t values[] = {-limit, -full, -4294967297LL, -4294967296LL, -1,
                              0, 1, 4294967295LL, 4294967296LL, full, limit-1};
    for (unsigned i = 0; i < LAGS; ++i) assert(!corr_get(&c, i));
    for (unsigned j = 0; j < sizeof(values)/sizeof(*values); ++j) {
        for (unsigned i = 0; i < LAGS; ++i)
            corr_set(&c, i, (i & 1) ? values[j] : -1-values[j]);
        for (unsigned i = 0; i < LAGS; ++i)
            assert(corr_get(&c, i) == ((i & 1) ? values[j] : -1-values[j]));
    }
    return 0;
}
