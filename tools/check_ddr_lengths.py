"""Screen LPDDR4X lengths in the routed KiCad 10 board against the router goals.

Sum straight trace lengths and the used vertical span of each through via.
This is a geometry check for the current two-terminal BGA nets. It does
not model package delay, coupling, stubs or propagation speed.
"""
import math
import sys
from collections import defaultdict
from pathlib import Path

from sch import find, parse


def xy(item, key):
    return tuple(map(float, find(item, key)[0][1:3]))


def measure(board):
    heights = {}
    z = 0
    stack = find(find(board, "setup")[0], "stackup")[0]
    for layer in find(stack, "layer"):
        thickness = find(layer, "thickness")
        if thickness:
            h = float(thickness[0][1])
            heights[layer[1]] = z + h / 2
            z += h

    lengths = defaultdict(float)
    contacts = defaultdict(list)
    for fp in find(board, "footprint"):
        x, y = xy(fp, "at")
        angle = math.radians(float((find(fp, "at")[0][3:] or [0])[0]))
        c, s = math.cos(angle), math.sin(angle)
        for pad in find(fp, "pad"):
            net = find(pad, "net")
            if net and net[0][1].startswith("LPDDR4_"):
                u, v = xy(pad, "at")
                contacts[net[0][1]].append(((x + c*u + s*v, y - s*u + c*v), "F.Cu"))

    if find(board, "arc"):
        raise ValueError("Arc length measurement is not implemented")
    for trace in find(board, "segment"):
        name = find(trace, "net")[0][1]
        if name.startswith("LPDDR4_"):
            layer = find(trace, "layer")[0][1]
            a, b = xy(trace, "start"), xy(trace, "end")
            lengths[name] += math.dist(a, b)
            contacts[name].extend([(a, layer), (b, layer)])
    for via in find(board, "via"):
        name = find(via, "net")[0][1]
        if name.startswith("LPDDR4_"):
            center = xy(via, "at")
            radius = float(find(via, "size")[0][1]) / 2
            layers = {heights[layer] for point, layer in contacts[name]
                      if math.dist(center, point) <= radius}
            if len(layers) < 2:
                raise ValueError(f"Check via contacts manually on {name} at {center}")
            lengths[name] += max(layers) - min(layers)
    return dict(lengths)


def main():
    path = Path(__file__).resolve().parents[1] / "hardware/synth/replicant_synth.kicad_pcb"
    lengths = measure(parse(path.read_text())[0])
    print("Pair              P (mm)   N (mm)   Difference (mm)")
    failed = False
    for channel in "AB":
        for signal in ("CLK", "DQS0", "DQS1"):
            pair = f"LPDDR4_{channel}_{signal}"
            p, n = (lengths[f"{pair}_{polarity}"] for polarity in "PN")
            delta = abs(p - n)
            print(f"{pair:16} {p:7.3f}  {n:7.3f}   {delta:7.3f}")
            failed |= delta > 0.10
    print("\nGroup             Spread (mm)   Goal (mm)    Shortest / longest")
    for ch in "AB":
        groups = {"CA": (["CLK_P", "CLK_N", "CKE0", "CS0n", "ODT0_CA"] +
                         [f"A{i}" for i in range(6)], 1.25)}
        for byte in range(2):
            groups[f"BYTE{byte}"] = ([f"DQS{byte}_P", f"DQS{byte}_N", f"DM{byte}"] +
                                     [f"DQ{i}" for i in range(byte*8, byte*8+8)], 0.50)
        for group, (signals, goal) in groups.items():
            ordered = sorted((lengths[f"LPDDR4_{ch}_{sig}"], sig) for sig in signals)
            spread = ordered[-1][0] - ordered[0][0]
            print(f"{ch}_{group:12}   {spread:9.3f}   {goal:9.2f}     "
                  f"{ordered[0][1]} / {ordered[-1][1]}")
            failed |= spread > goal
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
