"""F10 causal protection experiments using the locked FE-512 detector."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_causal_fit import output_pcm
from .f10_dual_window import compare, dual
from .f10_joined import evaluate
from .f10_learned_guard import against, against_510, detector
from .f10_onset_eval import verify

MODEL = "9257485cc45d07521b77d30069c4b05b158524b5ab4644b321242704a26587d9"
BASE = "9eb6172078caddf9351c8d2cb1f9300508ce62e4228ea6989e0e59d0c28b89a4"
FADE = "c9f5485fb4668ce6169a8d937d4d22c4d8019082ef2167ccb51a7b1bf5ddfe13"


def consecutive(accumulate=False):
    previous = 0.

    def decide(score, threshold):
        nonlocal previous
        pair = previous > 0 and score > 0 and (not accumulate or previous+score > threshold)
        previous = score
        return bool(score > threshold or pair)
    return decide


def positive(score, threshold):
    return bool(score > 0 or score > threshold)


def highpass_mix(wet, dry):
    delta = dry.astype(float)-wet
    pole = np.exp(-2*np.pi*125/16000)
    low = 0.
    for i, value in enumerate(delta):
        low = pole*low+(1-pole)*value if value else 0.
        delta[i] -= low
    return output_pcm(wet+delta/3.)


def smooth_mix(wet, dry):
    delta = (dry.astype(float)-wet).reshape(-1, 256)
    padded = np.pad(delta, ((0, 0), (1, 1)), mode="edge")
    return output_pcm(wet+(padded[:, :-2]+2*delta+padded[:, 2:]).ravel()/12.)


def brief(y, ref, model, blend=False, fade=False, recent=False, mixer=None, confirm=False):
    # First full history ends at hop 32. Each decision sees through hop i.
    i = 32
    spans = []
    positives = set()
    mix = np.zeros(len(y)//256, dtype=bool) if recent else None

    def decide(score, threshold):
        nonlocal i
        i += 1
        if confirm and score > 0:
            positives.add(i)
        if recent and score > 0:
            mix[i:i+32] = True
        if 0 < score <= threshold:
            spans.append(slice(256*i, 256*(i+5)))
        return bool(score > threshold)

    result = dual(y, ref, immediate=True, trigger=detector(model, decision=decide))
    weight = np.zeros(len(y))
    window = np.ones(5*256)
    if fade:
        window[512:] = np.linspace(1., 0., 3*256)
    if confirm:
        short = np.r_[np.ones(512), np.linspace(1., 0., 256), np.zeros(512)]
    for span in spans:
        hop = span.start//256
        isolated = confirm and hop+1 not in positives and hop+2 not in positives
        envelope = short if isolated else window
        weight[span] = np.maximum(weight[span], envelope[:len(weight[span])])
    w = weight[256:]
    result[256:] = output_pcm(w*y[:-256]+(1-w)*result[256:])
    if mixer:
        result[256:] = mixer(result[256:], y[:-256])
    elif blend:
        mixed = output_pcm((2.*result[256:]+y[:-256])/3.)
        if recent:
            np.copyto(result[256:], mixed, where=np.repeat(mix[1:], 256))
        else:
            result[256:] = mixed
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--training", type=Path, help="development replay only")
    modes = parser.add_mutually_exclusive_group()
    for n, name in enumerate(("single", "accumulate", "brief", "blend", "fade"), 518):
        modes.add_argument("--"+name, dest="experiment", action="store_const", const=n,
                           help=f"FE-{n}")
    modes.add_argument("--recent", dest="experiment", action="store_const", const=526)
    modes.add_argument("--highpass", dest="experiment", action="store_const", const=527)
    modes.add_argument("--smooth", dest="experiment", action="store_const", const=528)
    modes.add_argument("--confirm", dest="experiment", action="store_const", const=531)
    parser.set_defaults(experiment=517)
    args = parser.parse_args()
    experiment = args.experiment
    path = args.folder/"FE_F10_512model.results.json"
    verify(path, MODEL)
    model = json.loads(path.read_bytes())["model"]

    def process(y, ref):
        if experiment >= 520:
            mixer = {527: highpass_mix, 528: smooth_mix, 531: smooth_mix}.get(experiment)
            return brief(y, ref, model, experiment >= 521, experiment >= 522,
                         recent=experiment == 526, mixer=mixer, confirm=experiment == 531)
        trigger = detector(model, decision=positive if experiment == 518 else consecutive(experiment == 519))
        return dual(y, ref, immediate=True, trigger=trigger)

    if args.training:
        data = compare(args.training, args.folder, process, 256)
        against_510(data, args.folder)
        against(data, args.folder, "512", BASE)
        if experiment >= 526:
            against(data, args.folder, "522", FADE)
        if experiment == 531:
            against(data, args.folder, "528",
                    "801bc7f23f5a637843d30418ec67dacf136c87fc2957887e158835e6da64faa3")
        if experiment >= 521:
            against(data, args.folder, "520",
                    "389eea39cf9670ca78688a844e3bcb706d1d51a68a64ba44af7d6d8d518b487d")
        if experiment == 518:
            against(data, args.folder, "517",
                    "f625d541aa418eea45b8ac51c9f06b644b4f766381c53306ca627400374143e2")
    else:
        data = evaluate(args.folder, process, 256)
    data.update(model_sha256=MODEL, experiment=experiment)
    args.result.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
