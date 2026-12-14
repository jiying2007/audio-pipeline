"""FE-F10-145 cubic response reference."""

import numpy as np

from f10_gap_filter import main
from f10_gap_shape import smooth


def oracle(x):
    m = smooth(x.astype(np.float64))
    q = smooth(m)
    return (3 * m - 3 * q + smooth(q)).astype("=f4")


if __name__ == "__main__":
    main(oracle)
