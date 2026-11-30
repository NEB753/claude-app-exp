"""
Denser salt marsh (2026-11-30 review: the marsh was almost bare up close). Adds jittered copies of every Spartina and
Needlerush point (base and outer-cell CSVs) in the SAME files, so the same HISM sets draw them: more triangles, no
more draw calls. Each point gets COPIES extra clumps 35-80 cm away at a random bearing, random yaw, scale x0.75-1.15,
z unchanged (the marsh is flat; the copies sit within a metre). Idempotent guard: a file whose row count is already
(1 + COPIES) x its original (marker file) is skipped.

    python SourceArt/Island/Tools/densify_marsh.py
"""
import csv
import glob
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
SCATTER = os.path.join(HERE, "..", "Masks", "Scatter")
SPECIES = ("Spartina", "Needlerush")
COPIES = 2
MARK = os.path.join(SCATTER, "densify_marsh_done.json")


def main():
    random.seed(1650)
    done = json.load(open(MARK)) if os.path.exists(MARK) else {}
    n_files = n_added = 0
    for sp in SPECIES:
        for f in glob.glob(os.path.join(SCATTER, sp + ".csv")) + glob.glob(os.path.join(SCATTER, "Outer", sp + "__*.csv")):
            key = os.path.relpath(f, SCATTER).replace("\\", "/")
            if key in done:
                continue
            rows = list(csv.reader(open(f, newline="")))
            head = [r for r in rows if r and r[0].startswith(("x", "#"))]
            data = [r for r in rows if r and not r[0].startswith(("x", "#"))]
            extra = []
            for r in data:
                x, y, z, s = float(r[0]), float(r[1]), float(r[2]), float(r[4])
                for _ in range(COPIES):
                    a, d = random.uniform(0, 2 * math.pi), random.uniform(35, 80)
                    e = list(r)
                    e[0], e[1] = "%.1f" % (x + d * math.cos(a)), "%.1f" % (y + d * math.sin(a))
                    e[2] = "%.2f" % z
                    e[3] = "%.1f" % random.uniform(0, 360)
                    e[4] = "%.3f" % (s * random.uniform(0.75, 1.15))
                    extra.append(e)
            with open(f, "w", newline="") as fh:
                csv.writer(fh).writerows(head + data + extra)
            done[key] = len(data)
            n_files += 1
            n_added += len(extra)
    json.dump(done, open(MARK, "w"), indent=1)
    print("densified %d files, +%d instances" % (n_files, n_added))


if __name__ == "__main__":
    main()
