"""
Widen the size spread of the understory shrubs (RedBay, WaxMyrtle, Yaupon), base and outer-cell CSVs, in place.
neb / the 2026-11-30 review: from 10 m the saplings read as identical clones (scale was 0.70-1.25, sd 0.16). Remaps
each file's scale column linearly onto 0.60-1.40 (keeping each instance's rank, so big ones stay big) and adds a
little per-instance jitter. Yaw was already uniform. Idempotent guard: files already spanning >= 0.79 are skipped.

    python SourceArt/Island/Tools/widen_shrub_scale.py
"""
import csv
import glob
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
SCATTER = os.path.join(HERE, "..", "Masks", "Scatter")
SPECIES = ("RedBay", "WaxMyrtle", "Yaupon")
LO, HI = 0.60, 1.40


def main():
    random.seed(1650)
    done = 0
    for sp in SPECIES:
        files = glob.glob(os.path.join(SCATTER, sp + ".csv")) + glob.glob(os.path.join(SCATTER, "Outer", sp + "__*.csv"))
        for f in files:
            rows = list(csv.reader(open(f, newline="")))
            head = [r for r in rows if r and r[0].startswith(("x", "#"))]
            data = [r for r in rows if r and not r[0].startswith(("x", "#"))]
            if not data:
                continue
            sc = [float(r[4]) for r in data]
            a, b = min(sc), max(sc)
            if b - a >= 0.79:
                continue
            for r in data:
                t = (float(r[4]) - a) / max(b - a, 1e-6)
                r[4] = "%.3f" % min(HI, max(LO, LO + t * (HI - LO) + random.uniform(-0.04, 0.04)))
            with open(f, "w", newline="") as fh:
                csv.writer(fh).writerows(head + data)
            done += 1
    print("widened %d files" % done)


if __name__ == "__main__":
    main()
