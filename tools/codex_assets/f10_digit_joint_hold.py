"""Only a joint trigger starts the support timer."""
from f10_digit_hold import held, interval, main


def joint(mask, primary, b, extra, direct):
    return (direct | held(mask, extra, 20) | (mask & b)
            | interval(mask, primary & b, primary & b, 18))


if __name__ == "__main__":
    main(["ae0d24fecf62806d453c8a92f201ec5a60bd9f67977779eaafbe7e2c8bcc9a39","75005efe79db7d2e62e5eaf217747ae66d83488ea68a7e62512e935964550f05"], joint)
