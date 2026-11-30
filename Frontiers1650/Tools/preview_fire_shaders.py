"""
Numpy port of the fire shaders in Content/Python/make_fire_burndown.py (M_CoalBed, M_FireLog), to look at them without
the editor. Same maths, crude lighting (base colour lit flat + emissive, exposure tonemap). Not the engine render.

  python3 Tools/preview_fire_shaders.py out.png
Rows: coal bed at (Glow, Ash) = hot fire, morning embers, cooling, cold; logs at Char 0 / 0.45 / 0.8 / 1 with Glow
0.8 then the same with Glow 0 (cold charcoal).
"""
import sys

import numpy as np
from PIL import Image


def fr(x):
    return x - np.floor(x)


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def vor(P):
    cp = np.floor(P)
    cf = P - cp
    d1 = np.full(P.shape[:2], 8.0)
    d2 = np.full(P.shape[:2], 8.0)
    idv = np.zeros_like(P)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            g = np.array([i, j], float)
            c = cp + g
            o = fr(np.sin(np.stack([c @ [127.1, 311.7], c @ [269.5, 183.3]], -1)) * 43758.5453)
            rv = g + o - cf
            d = (rv ** 2).sum(-1)
            m1 = d < d1
            m2 = (~m1) & (d < d2)
            d2 = np.where(m1, d1, np.where(m2, d, d2))
            idv = np.where(m1[..., None], c, idv)
            d1 = np.where(m1, d, d1)
    return np.sqrt(d2) - np.sqrt(d1), fr(np.sin(idv @ [12.9898, 78.233]) * 43758.5453)


def h2(q):
    return fr(np.sin(q @ [127.1, 311.7]) * 43758.5453)


def vn(Q):
    ni = np.floor(Q)
    nf = Q - ni
    nf = nf * nf * (3 - 2 * nf)
    a, b, c, d = h2(ni), h2(ni + [1, 0]), h2(ni + [0, 1]), h2(ni + [1, 1])
    top = a + (b - a) * nf[..., 0]
    bot = c + (d - c) * nf[..., 0]
    return top + (bot - top) * nf[..., 1]


def lerp3(a, b, t):
    return a * (1 - t[..., None]) + b * t[..., None]


def coal(glow, ash, R=42.0, N=300, t=0.0):
    x = np.linspace(-R * 1.05, R * 1.05, N)
    X, Y = np.meshgrid(x, x)
    D = np.stack([X, Y], -1)
    r = np.hypot(X, Y) / R
    a = np.arctan2(Y, X)
    wob = np.sin(a * 5 + 1.3) * .05 + np.sin(a * 9 + .4) * .035 + np.sin(a * 19 + 2) * .02
    edge, cellH = vor(D / 3.4)
    edge2, cellH2 = vor(D / 1.1)
    v, v2 = vn(D / 9.0), vn(D / 2.5)
    rr = r + wob + (v - .5) * .12
    mask = 1 - sm(.86, .96, rr + (cellH - .5) * .06)
    ashDisc = 1 - sm(.12 + .42 * ash, .3 + .42 * ash, rr)
    chance = (.6 + (.22 - .6) * ashDisc) * (1 - sm(.72, .92, rr))
    isC = (cellH <= chance) * sm(.02, .16, edge + (v2 - .5) * .08)
    grit = (cellH2 <= .38 + (.12 - .38) * ashDisc) * sm(0, .12, edge2) * (1 - sm(.8, .95, rr))
    A = np.array([1, .97, .93]) * (.30 * (.7 + .35 * v + .25 * v2) * (1 + .3 * ashDisc))[..., None]
    C = np.array([.03, .027, .025]) * ((.8 + cellH * .6) * (.7 + .4 * sm(0, .25, edge)))[..., None]
    Dt = np.array([.075, .056, .042]) * (.85 + v2 * .3)[..., None]
    base = lerp3(A, A * .25, grit * .85)
    base = lerp3(base, C, isC)
    base = lerp3(base, Dt, sm(.62, .9, rr))
    centre = 1 - sm(.05, .85, rr)
    heat = glow * centre
    pulse = .65 + .35 * np.sin(t * (.35 + cellH * .6) + cellH * 6.283)
    skin = sm(.35, .75, v + (1 - glow) * .5)
    cE = isC * (1 - .75 * skin) * (.55 + .45 * v2)
    gE = grit * .35 * (1 - skin)
    h = np.clip(heat * pulse * 1.3, 0, 1)
    col = lerp3(np.array([.7, .04, .008]) + 0 * h[..., None], np.array([5, 1.4, .22]) + 0 * h[..., None], h * h)
    em = col * (h * (cE + gE))[..., None]
    return shade(base, em, mask)


def logpatch(char, glow, N=300, t=0.0):
    u = np.linspace(0, 1, N)
    U, V = np.meshgrid(u, u)
    UV = np.stack([U, V], -1)
    bark = np.array([.20, .14, .09]) * (.6 + .6 * vn(UV * [4, 30]))[..., None]   # stand-in bark: streaky brown
    edge, cellH = vor(UV * 14.0)
    v, v2 = vn(UV * 3.0), vn(UV * 11.0)
    front = char * 1.35 - .2
    charMask = sm(v - .12, v + .12, front)
    scorch = sm(v - .45, v - .05, front)
    crack = 1 - sm(.015, .06, edge)
    bark = bark * (1 + (.35 - 1) * scorch)[..., None]
    cc = np.array([.03, .027, .024]) * ((.75 + cellH * .5) * (.85 + .3 * v2) * (.45 + .55 * sm(0, .1, edge)))[..., None]
    skin = charMask * np.clip(1 - glow * 1.6, 0, 1) * sm(.08, .3, edge) * sm(.55, .85, v2) * (cellH >= .35) * .4
    base = lerp3(bark, cc, charMask)
    base = lerp3(base, np.array([.34, .33, .31]) + 0 * base, skin)
    pulse = .7 + .3 * np.sin(t * (.6 + cellH * .9) + cellH * 6.283)
    heat = glow * pulse
    hot = lerp3(np.array([.9, .06, .01]) + 0 * base, np.array([4, 1.1, .18]) + 0 * base, np.clip(heat * heat, 0, 1))
    e = charMask * (crack * (.6 + .4 * v2) + .025 * (1 - skin)) * heat
    return shade(base, hot * e[..., None], np.ones_like(U))


def shade(base, em, mask):
    lit = base * 1.0 + em
    img = (1 - np.exp(-lit * 1.6)) ** (1 / 2.2)
    ground = np.array([.11, .09, .07]) ** (1 / 2.2)
    img = img * mask[..., None] + ground * (1 - mask[..., None])
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def main(out):
    rows = [np.concatenate([coal(.95, .3), coal(.6, .67), coal(.25, .67), coal(0, 1)], 1),
            np.concatenate([logpatch(c, .8) for c in (0, .45, .8, 1)], 1),
            np.concatenate([logpatch(c, 0) for c in (0, .45, .8, 1)], 1)]
    Image.fromarray(np.concatenate(rows, 0)).save(out)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fire_preview.png")
