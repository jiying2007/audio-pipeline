"""FE-F10-147 reference for one contiguous gap, preserving its first frame."""

from f10_gap_cubic import oracle
from f10_gap_filter import main


def skip_first(x):
    y = oracle(x)
    y[0] = x[0]
    return y


if __name__ == "__main__":
    main(skip_first)
