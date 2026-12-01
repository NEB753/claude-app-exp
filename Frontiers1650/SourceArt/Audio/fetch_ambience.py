"""
Island ambience sources: real field recordings from Wikimedia Commons, licences limited to CC0 / public domain /
CC BY (commercial use allowed; no NC, no SA). Downloads into _raw/ (gitignored), then makes the game files in
Ambience/: WAV beds are cut to a 48 s mono loop with a 3 s equal-power crossfade (seamless) and peak-normalised to
-3 dBFS; small OGG one-shots are copied as they are. Writes sources.json (title, author, licence, page) for
ASSET_ATTRIBUTION.md. Needs numpy.

    python SourceArt/Audio/fetch_ambience.py
"""
import json
import os
import re
import time
import urllib.parse
import urllib.error
import urllib.request
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "_raw")
OUT = os.path.join(HERE, "Ambience")
UA = {"User-Agent": "Frontiers1650-asset-fetch/1.0 (indie game; CC0/CC-BY audio)"}
OK_LICENCES = ("CC0", "Public domain", "CC BY 2.0", "CC BY 2.5", "CC BY 3.0", "CC BY 4.0")

# game asset name: (Commons file title, role, loop?)
SOURCES = {
    "A_Wind_Pines": ("File:Wind in forest (Gravity Sound).wav", "wind through the forest canopy", True),
    "A_Forest_Birds": ("File:Forest ambience (Gravity Sound).wav", "daytime forest bed (birds)", True),
    "A_Insects": ("File:Cicada 20200619.wav", "cicada chorus (summer insects)", True),
    "A_Marsh": ("File:Pseudacris triseriata chorus.wav", "chorus frogs (marsh bed; close relative of NC's upland chorus frog)", True),
    "A_Surf": ("File:Wave (Gravity Sound).wav", "waves on the shore", True),
    "OS_Gull_Western": ("File:Western Gull Golden Gate National Recreation Area.ogg", "gull calls (NPS recording)", False),
    # "File:Gull 1.ogg" (PD) is left out: UE 5.7's importer rejects its encoding.
    "OS_Woodpecker_Drum": ("File:Spillkråka trummar - Dendrocopos martius..ogg", "woodpecker drumming", False),
}
LOOP_S, FADE_S = 48.0, 3.0


def api(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for i in range(5):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
        except Exception:
            time.sleep(10 * (i + 1))
    raise RuntimeError("Commons API unreachable")


def strip(html):
    return re.sub(r"\s+", " ", re.sub("<[^>]+>", "", html or "")).strip()


def read_riff(path):
    """Minimal RIFF reader for what the wave module refuses (IEEE float, WAVE_FORMAT_EXTENSIBLE)."""
    import struct
    d = open(path, "rb").read()
    pos, fmt, data = 12, None, None
    while pos + 8 <= len(d):
        cid, size = d[pos:pos + 4], struct.unpack("<I", d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            tag, ch, sr = struct.unpack("<HHI", body[:8])
            bits = struct.unpack("<H", body[14:16])[0]
            if tag == 0xFFFE:
                tag = struct.unpack("<H", body[24:26])[0]
            fmt = (tag, ch, sr, bits)
        elif cid == b"data":
            data = body
        pos += 8 + size + (size & 1)
    tag, ch, sr, bits = fmt
    if tag == 3:
        a = np.frombuffer(data[:len(data) // (bits // 8) * (bits // 8)], dtype="<f4" if bits == 32 else "<f8").astype(np.float32)
    elif tag == 1 and bits == 16:
        a = np.frombuffer(data[:len(data) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
    elif tag == 1 and bits == 24:
        b = np.frombuffer(data[:len(data) // 3 * 3], dtype=np.uint8).reshape(-1, 3)
        i = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        a = np.where(i >= 1 << 23, i - (1 << 24), i).astype(np.float32) / float(1 << 23)
    else:
        raise RuntimeError("unsupported wav format tag %d / %d bits" % (tag, bits))
    a = a[:len(a) // ch * ch]
    return a.reshape(-1, ch).mean(axis=1), sr


def read_wav(path):
    try:
        wave.open(path, "rb").close()
    except wave.Error:
        return read_riff(path)
    with wave.open(path, "rb") as w:
        ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw == 2:
        a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        i = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        i = np.where(i >= 1 << 23, i - (1 << 24), i)
        a = i.astype(np.float32) / float(1 << 23)
    elif sw == 4:
        a = np.frombuffer(raw, dtype="<i4").astype(np.float32) / float(1 << 31)
    else:
        raise RuntimeError("unsupported sample width %d" % sw)
    return a.reshape(-1, ch).mean(axis=1), sr


def loop_wav(src, dst):
    a, sr = read_wav(src)
    L, F = int(LOOP_S * sr), int(FADE_S * sr)
    if len(a) < L + F:  # short source: loop what there is
        L = max(int(len(a) * 0.8), sr)
        F = min(F, len(a) - L)
    # start where the level is typical (skip handling noise at the head)
    start = min(int(1.0 * sr), len(a) - (L + F))
    seg = a[start:start + L + F]
    t = np.linspace(0, np.pi / 2, F, dtype=np.float32)
    out = seg[:L].copy()
    out[:F] = seg[:F] * np.sin(t) + seg[L:L + F] * np.cos(t)
    out *= 0.708 / max(1e-6, float(np.abs(out).max()))  # -3 dBFS peak
    pcm = (np.clip(out, -1, 1) * 32767).astype("<i2")
    with wave.open(dst, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return len(out) / sr, sr


def main():
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    info = api({"action": "query", "format": "json", "titles": "|".join(t for t, _, _ in SOURCES.values()),
                "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime"})
    by_title = {p["title"]: p for p in info["query"]["pages"].values()}
    record = []
    for name, (title, role, is_loop) in SOURCES.items():
        p = by_title.get(title) or by_title.get(title.replace("_", " "))
        if not p or "imageinfo" not in p:
            print("MISSING", title)
            continue
        ii = p["imageinfo"][0]
        md = ii["extmetadata"]
        lic = strip(md.get("LicenseShortName", {}).get("value"))
        if not lic.startswith(OK_LICENCES) or "SA" in lic or "NC" in lic:
            print("SKIP (licence %s) %s" % (lic, title))
            continue
        url = ii["url"].split("?")[0]
        ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
        raw = os.path.join(RAW, name + ext)
        for i in range(6):
            if os.path.exists(raw):
                break
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                    data = r.read()
                open(raw, "wb").write(data)
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    raise
                time.sleep(30 * (i + 1))  # Wikimedia rate limit
        time.sleep(5)
        if ext == ".wav":
            dur, sr = loop_wav(raw, os.path.join(OUT, name + ".wav"))
            made = "%s.wav (%.0f s mono %d Hz loop)" % (name, dur, sr)
        else:
            open(os.path.join(OUT, name + ext), "wb").write(open(raw, "rb").read())
            made = name + ext
        record.append({"asset": name, "file": made, "title": title.replace("File:", ""), "role": role,
                       "author": strip(md.get("Artist", {}).get("value")), "licence": lic,
                       "licence_url": strip(md.get("LicenseUrl", {}).get("value")),
                       "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))})
        print("%-20s %-12s %s" % (name, lic, made))
    json.dump(record, open(os.path.join(HERE, "sources.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
