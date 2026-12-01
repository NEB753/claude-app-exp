"""
Footstep and tree-chopping sounds for Frontiers: 1650 (2026-11-30). Licences limited to CC0 and CC BY (no NC, no SA).

Sources:
  OpenGameArt single-step and one-shot packs (CC0 unless noted), used as they are:
    TinyWorlds "Different steps on wood, stone, leaves, gravel and mud"   CC0
    qubodup "Fantozzi's Footsteps (Grass/Sand & Stone)"                   CC0
    rubberduck "25 CC0 mud sfx"                                           CC0
    qubodup "42 snow and gravel footsteps" (Corsica_S)                    CC0  (crunchy shell-hash stand-in)
    Lamoot "Water Step Splashes (Yo Frankie!)"                            CC BY 3.0 (Blender Foundation, Yo Frankie!)
    Peludo "Water Splash and sand footsteps"                              CC0
    qubodup "35 wooden cracks/hits/destructions" (independent.nu)         CC0  (axe chops, branch lop, impact)
    AntumDeluge "Tree Creaking"                                           CC0
    Lamoot "Tree Falling (Yo Frankie!)"                                   CC BY 3.0
  Wikimedia Commons, Gravity Sound walking recordings (CC BY 4.0, WAV): sliced here into single steps
  (onset detection on a 10 ms RMS envelope; 380 ms windows with a 60 ms fade-out; peak -6 dBFS; mono 16-bit).

Outputs (the game files; _raw/ is gitignored):
  Footsteps/<Surface>/*.wav|ogg|flac     Surface = Dirt, Leaves, Grass, Sand, Mud, Water, Wood, Stone, Shell
                                         (setup_footsteps.py imports them; "run" in a name = run list)
  Chop/Chop_01..08, Chop/Lop, Chop/TreeCreak, Chop/TreeFall, Chop/TreeImpact (setup_chopping.py names)
  footsteps_chop_sources.json            per-file title / author / licence / page, for ASSET_ATTRIBUTION.md

    python SourceArt/Audio/fetch_footsteps_chop.py
"""
import glob
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
import zipfile

import numpy as np

import fetch_ambience as fa   # Commons API helper and the WAV/RIFF reader

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "_raw", "oga")
RAWC = os.path.join(HERE, "_raw", "commons")
FOOT = os.path.join(HERE, "Footsteps")
CHOP = os.path.join(HERE, "Chop")
UA = {"User-Agent": "Frontiers1650-asset-fetch/1.0 (indie game; CC0/CC-BY audio)"}
OGA = "https://opengameart.org/sites/default/files/"
SEVENZIP = r"C:\Program Files\7-Zip\7z.exe"
CC0 = ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/")
BY3 = ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/")
BY4 = ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")

# archive or file -> (author, title, licence, page)
PACKS = {
    "[kdd]DifferentSteps_0.zip": ("TinyWorlds", "Different steps on wood, stone, leaves, gravel and mud", CC0,
                                  "https://opengameart.org/content/different-steps-on-wood-stone-leaves-gravel-and-mud"),
    "Fantozzi-footsteps.7z": ("qubodup (recorded by Fantozzi)", "Fantozzi's Footsteps (Grass/Sand & Stone)", CC0,
                              "https://opengameart.org/content/fantozzis-footsteps-grasssand-stone"),
    "25-CC0-mud-sfx.zip": ("rubberduck", "25 CC0 mud sfx", CC0, "https://opengameart.org/content/25-cc0-mud-sfx"),
    "corsica_s-walking_in_snow.7z": ("qubodup (recorded by Corsica_S)", "42 snow and gravel footsteps", CC0,
                                     "https://opengameart.org/content/42-snow-and-gravel-footsteps"),
    "sfx_step_water_l.flac": ("Lamoot (Yo Frankie!, Blender Foundation)", "Water Step Splashes (Yo Frankie!)", BY3,
                              "https://opengameart.org/content/water-step-splashes-yo-frankie"),
    "sfx_step_water_r.flac": ("Lamoot (Yo Frankie!, Blender Foundation)", "Water Step Splashes (Yo Frankie!)", BY3,
                              "https://opengameart.org/content/water-step-splashes-yo-frankie"),
    "splash1_0.wav": ("Peludo", "Water Splash and sand footsteps", CC0,
                      "https://opengameart.org/content/water-splash-and-sand-footsteps"),
    "splash2_0.wav": ("Peludo", "Water Splash and sand footsteps", CC0,
                      "https://opengameart.org/content/water-splash-and-sand-footsteps"),
    "independent_nu_ljudbank-wood_crack_hit_destruction.7z": ("qubodup (independent.nu ljudbank)",
                                                              "35 wooden cracks/hits/destructions", CC0,
                                                              "https://opengameart.org/content/35-wooden-crackshitsdestructions"),
    "tree_creak.flac": ("AntumDeluge", "Tree Creaking", CC0, "https://opengameart.org/content/tree-creaking"),
    "tree_falling.flac": ("Lamoot (Yo Frankie!, Blender Foundation)", "Tree Falling (Yo Frankie!)", BY3,
                          "https://opengameart.org/content/tree-falling-yo-frankie"),
}
# Commons walking recordings to slice: surface -> [(file title, steps wanted)]
SLICE = {
    "Dirt": [("File:Walking in woods (Gravity Sound).wav", 6)],
    "Leaves": [("File:Walking through leaves and sticks (Gravity Sound).wav", 4)],
    "Grass": [("File:Walking on grass (Gravity Sound).wav", 6)],
    "Wood": [("File:Walking on small wooden bridge (Gravity Sound).wav", 5)],
}


def download(name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        req = urllib.request.Request(OGA + urllib.parse.quote(name), headers=UA)
        open(p, "wb").write(urllib.request.urlopen(req, timeout=120).read())
    return p


def extract(p):
    d = os.path.splitext(p)[0] + "_x"
    if not os.path.isdir(d):
        os.makedirs(d)
        if p.endswith(".zip"):
            zipfile.ZipFile(p).extractall(d)
        else:
            subprocess.run([SEVENZIP, "x", "-y", "-o" + d, p], check=True, stdout=subprocess.DEVNULL)
    return d


def slice_steps(src, n, sr_out_name):
    a, sr = fa.read_wav(src)
    hop = int(0.01 * sr)
    env = np.sqrt(np.convolve(a * a, np.ones(hop) / hop, mode="same"))[::hop]
    floor = np.percentile(env, 30)
    thr = floor + 0.35 * (np.percentile(env, 99) - floor)
    onsets, last = [], -1e9
    for i in range(1, len(env)):
        if env[i] > thr and env[i - 1] <= thr and (i - last) * 0.01 > 0.35:
            onsets.append(i)
            last = i
    win, fade = int(0.38 * sr), int(0.06 * sr)
    cands = []
    for o in onsets:
        s = max(0, o * hop - int(0.03 * sr))
        seg = a[s:s + win].copy()
        if len(seg) < win:
            continue
        pk = float(np.abs(seg).max())
        cands.append((pk, s, seg))
    if not cands:
        return []
    med = np.median([c[0] for c in cands])
    cands = sorted(cands, key=lambda c: abs(np.log(c[0] / med)))[:n]   # the most typical-loudness steps
    out = []
    for k, (pk, s, seg) in enumerate(sorted(cands, key=lambda c: c[1])):
        seg[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        seg[:int(0.005 * sr)] *= np.linspace(0, 1, int(0.005 * sr), dtype=np.float32)
        seg *= 0.5 / max(pk, 1e-6)
        dst = "%s_%02d.wav" % (sr_out_name, k + 1)
        with wave.open(dst, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((np.clip(seg, -1, 1) * 32767).astype("<i2").tobytes())
        out.append((dst, s / sr))
    return out


def main():
    for d in (RAW, RAWC, FOOT, CHOP):
        os.makedirs(d, exist_ok=True)
    rec = []

    def put(src, dst_dir, dst_name, pack, note=""):
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, dst_name + os.path.splitext(src)[1])
        shutil.copyfile(src, dst)
        author, title, (lic, lic_url), page = PACKS[pack]
        rec.append({"file": os.path.relpath(dst, HERE).replace("\\", "/"), "source_file": os.path.basename(src),
                    "title": title, "author": author, "licence": lic, "licence_url": lic_url, "page": page, "note": note})

    x = {k: (extract(download(k)) if k.endswith((".zip", ".7z")) else download(k)) for k in PACKS}
    kdd = x["[kdd]DifferentSteps_0.zip"]
    for i, f in enumerate(sorted(glob.glob(os.path.join(glob.escape(kdd), "**", "wood*.ogg"), recursive=True))):
        put(f, os.path.join(FOOT, "Wood"), "Wood_kdd_%02d" % (i + 1), "[kdd]DifferentSteps_0.zip")
    for i, f in enumerate(sorted(glob.glob(os.path.join(glob.escape(kdd), "**", "leaves*.ogg"), recursive=True))):
        put(f, os.path.join(FOOT, "Leaves"), "Leaves_kdd_%02d" % (i + 1), "[kdd]DifferentSteps_0.zip")
    for f in glob.glob(os.path.join(glob.escape(kdd), "**", "stone*.ogg"), recursive=True):
        put(f, os.path.join(FOOT, "Stone"), "Stone_kdd_01", "[kdd]DifferentSteps_0.zip")
    for f in glob.glob(os.path.join(glob.escape(kdd), "**", "gravel*.ogg"), recursive=True):
        put(f, os.path.join(FOOT, "Shell"), "Shell_kdd_01", "[kdd]DifferentSteps_0.zip", "gravel step (shell hash stand-in)")
    for f in glob.glob(os.path.join(glob.escape(kdd), "**", "mud*.ogg"), recursive=True):
        put(f, os.path.join(FOOT, "Mud"), "Mud_kdd_01", "[kdd]DifferentSteps_0.zip")
    fz = x["Fantozzi-footsteps.7z"]
    for kind, surf in (("Sand", "Sand"), ("Stone", "Stone")):
        for i, f in enumerate(sorted(glob.glob(os.path.join(glob.escape(fz), "**", "flac", "Fantozzi-%s*.flac" % kind), recursive=True))):
            put(f, os.path.join(FOOT, surf), "%s_fantozzi_%02d" % (surf, i + 1), "Fantozzi-footsteps.7z")
    mud = sorted(glob.glob(os.path.join(glob.escape(x["25-CC0-mud-sfx.zip"]), "**", "mud_*.ogg"), recursive=True))
    for i, f in enumerate(mud[:8]):
        put(f, os.path.join(FOOT, "Mud"), "Mud_rubberduck_%02d" % (i + 1), "25-CC0-mud-sfx.zip")
    gr = sorted(glob.glob(os.path.join(glob.escape(x["corsica_s-walking_in_snow.7z"]), "**", "*gravel_0*.flac"), recursive=True))
    for i, f in enumerate(gr[:6]):
        put(f, os.path.join(FOOT, "Shell"), "Shell_corsica_%02d" % (i + 1), "corsica_s-walking_in_snow.7z",
            "snow-covered gravel crunch, used for shell hash")
    for k, nm in (("sfx_step_water_l.flac", "Water_frankie_01"), ("sfx_step_water_r.flac", "Water_frankie_02"),
                  ("splash1_0.wav", "Water_peludo_01"), ("splash2_0.wav", "Water_peludo_02")):
        put(x[k], os.path.join(FOOT, "Water"), nm, k)
    wc = x["independent_nu_ljudbank-wood_crack_hit_destruction.7z"]
    hits = sorted(glob.glob(os.path.join(glob.escape(wc), "**", "impactwood*.flac"), recursive=True))
    cracks = sorted(glob.glob(os.path.join(glob.escape(wc), "**", "crack*.flac"), recursive=True))
    pk = "independent_nu_ljudbank-wood_crack_hit_destruction.7z"
    for i, f in enumerate(hits[:8]):
        put(f, CHOP, "Chop_%02d" % (i + 1), pk, "wood impact used as an axe bite")
    if len(hits) > 8:
        put(max(hits[8:], key=os.path.getsize), CHOP, "TreeImpact", pk, "largest remaining wood impact (felled trunk landing)")
    if cracks:
        put(cracks[0], CHOP, "Lop", pk, "branch crack (lopping)")
    put(x["tree_creak.flac"], CHOP, "TreeCreak", "tree_creak.flac")
    put(x["tree_falling.flac"], CHOP, "TreeFall", "tree_falling.flac")

    # Commons recordings, sliced
    titles = [t for v in SLICE.values() for t, _ in v]
    info = fa.api({"action": "query", "format": "json", "titles": "|".join(titles), "prop": "imageinfo",
                   "iiprop": "url|extmetadata"})
    by_title = {p["title"]: p for p in info["query"]["pages"].values()}
    for surf, items in SLICE.items():
        for title, n in items:
            p = by_title[title]
            ii = p["imageinfo"][0]
            lic = ii["extmetadata"]["LicenseShortName"]["value"]
            if not lic.startswith(fa.OK_LICENCES):
                print("skip (licence %s): %s" % (lic, title))
                continue
            raw = os.path.join(RAWC, title[5:])
            if not os.path.exists(raw):
                for attempt in range(6):   # Commons answers 429 to quick successive downloads
                    try:
                        data = urllib.request.urlopen(urllib.request.Request(ii["url"], headers=UA), timeout=300).read()
                        break
                    except urllib.error.HTTPError as e:
                        if e.code != 429 or attempt == 5:
                            raise
                        time.sleep(20 * (attempt + 1))
                open(raw, "wb").write(data)
            os.makedirs(os.path.join(FOOT, surf), exist_ok=True)
            for dst, t0 in slice_steps(raw, n, os.path.join(FOOT, surf, "%s_gravity" % surf)):
                rec.append({"file": os.path.relpath(dst, HERE).replace("\\", "/"), "source_file": title[5:],
                            "title": title[5:], "author": fa.strip(ii["extmetadata"]["Artist"]["value"]),
                            "licence": lic, "licence_url": BY4[1] if lic == "CC BY 4.0" else "",
                            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                            "note": "single step cut at %.2f s" % t0})
    json.dump(rec, open(os.path.join(HERE, "footsteps_chop_sources.json"), "w"), indent=1)
    by = {}
    for r in rec:
        k = r["file"].split("/")[1] if r["file"].startswith("Footsteps/") else "Chop"
        by[k] = by.get(k, 0) + 1
    print("files:", by)


if __name__ == "__main__":
    main()
