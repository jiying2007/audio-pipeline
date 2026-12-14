"""FE-F10-146 single contiguous gap with a known recovery frame."""

from f10_gap_cubic import oracle
from f10_gap_filter import main


def confirmed(x):
    # The last aligned output coincides with the first recovered input.
    y = oracle(x)
    y[-1] = x[-1]
    return y


if __name__ == "__main__":
    main(confirmed)
