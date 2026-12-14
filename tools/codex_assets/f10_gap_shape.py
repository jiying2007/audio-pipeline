"""FE-F10-144 reference response for aligned, explicitly missing frames."""

import numpy as np

from f10_gap_filter import main


def smooth(x):
    p = np.pad(x, ((0, 0), (1, 1)), mode="edge")
    return (p[:, :-2] + 2 * x + p[:, 2:]) * .25


def oracle(x):
    m = smooth(x.astype(np.float64))
    return (2 * m - smooth(m)).astype("=f4")


if __name__ == "__main__":
    main(oracle)
