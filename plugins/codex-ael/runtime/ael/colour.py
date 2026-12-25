"""What the colour of an ordinary eclipse photograph says about the temperature of the corona.

The inner corona is not perfectly white. Hot iron adds a little light of its own: Fe XIV in the green (530.3 nm, plasma
near 2 million degrees) and Fe X in the red (637.4 nm, near 1 million). In the three colours of a camera that light is
less than a thousandth of the total, far below anything a brightness filter shows. This module takes it out of linear RGB
stacks and says, with controls, whether what came out is there:

1. :func:`unroll_light` samples the three channels around the Sun with one smoothing for all;
2. :func:`align_channels` removes the small displacement, scale and blur between channels (a low Sun and most lenses
   leave some), fitted with the light of the same camera;
3. :func:`colour_map` removes, ring by ring and inside a band of angles, everything that the brightness explains, and
   keeps two residues: **hot** (green, without what the red also has) and **cold** (red, without what the green has);
4. :func:`combine` adds cameras, each with its own weight, in any order;
5. :func:`compare` tests a map against a satellite or against other cameras with every rotation and mirror as the null;
6. :func:`red_alone` repeats the cold map without the green anywhere: the cold map must not be the hot one upside down.

No step looks at a satellite before the test. The recipe was frozen on two eclipses and then run unchanged on the
photographs of volunteers it had never seen (``docs/COLOUR.md``). Afterwards, in review, one step of the
sum was corrected. The thresholds of the verdict are the ones written down before those runs, except ``FALSE_FACTOR`` and
``HALF_SIGMA``, which are later and stricter.

What the maps are **not**: a temperature in kelvin, nor an identification of the spectral line. They say where the light of
the camera is a little greener or redder than its brightness explains, and the test says whether that follows the plasma of
2 or of 1 million degrees. The two maps are not independent of one another: each has a part of the other colour taken out.

Array convention of this module: ``light`` is ``(3, n_pa, n_r)`` in R, G, B, with position angle from **solar** north through
east in steps of 0.25° and radii :data:`RADII` in solar radii.
"""
from __future__ import annotations

import datetime as _dt
import contextlib
import json
import math
import warnings
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import ndimage as nd

from .coronagraph import SolarFrame

__all__ = ["RADII", "PA", "unroll_light", "hydrogen_mask", "align_channels", "channel_shift", "ColourMap", "colour_map",
           "red_alone", "combine", "compare", "satellite_map", "white_light", "strength", "false_colours", "inject", "judge", "view",
           "paint", "sheet", "read_satellite", "save_measurement", "load_measurement", "solar_p_angle_deg",
           "colour_from_config"]

N_PA = 1440
PA = np.arange(N_PA) * 360.0 / N_PA
RADII = np.round(np.arange(1.035, 2.6, .004), 6)
_DR, _DPA = .004, math.radians(.25)

SMOOTH_RSUN = .0087            # one smoothing for the three channels, in solar radii
BAND = (2, 12)                 # the test: gaussians of 0.5 and 3 degrees along the angle, in samples of 0.25 degrees
VIEW_BAND = (2, 24)            # the picture: 0.5 to 6 degrees
ZONES = ((1.10, 1.27), (1.27, 1.60))

# Written down before the runs on photographs that the recipe had never seen (docs/COLOUR.md). Not to be moved to pass.
MIN_COVER, MIN_WHITE = .85, .80          # a camera enters: data on the circle, and the same white-light detail
PASS_SIGMA, OTHER_SIGMA = 5.0, 3.0       # against the satellite of that minute; against the one of another eclipse
HALF_SIGMA = 3.0                         # added later, stricter: each half of the cameras alone, and the red without the green
PEAK_DEG = 1.0                           # the best rotation must be the true one
FALSE_FACTOR = 2.0                       # added later, stricter: times the strongest colour that brightness alone can fake
MIN_SATELLITE = .95                      # part of the zone that the satellite must see


@contextlib.contextmanager
def _quiet():
    """Rings without data are normal here: numpy need not warn about them."""
    with np.errstate(all="ignore"), warnings.catch_warnings():
        for text in ("Mean of empty slice", "All-NaN", "Degrees of freedom"):
            warnings.filterwarnings("ignore", message=text, category=RuntimeWarning)
        yield


def _pa(x, s):
    return nd.gaussian_filter1d(x, s, axis=0, mode="wrap")


def _rad(x, s):
    return nd.gaussian_filter1d(x, s, axis=1, mode="nearest")


def _band(x, s1, s2, sr=2.0):
    """Difference of two gaussians along the angle (and one of ``sr`` samples along the radius), NaN where x is."""
    k = np.isfinite(x)
    y, kk = np.where(k, x, 0.0).astype("f8"), k.astype("f8")
    g = lambda s: _rad(_pa(y, s), sr) / np.maximum(_rad(_pa(kk, s), sr), 1e-3)
    return np.where(k, g(s1) - g(s2), np.nan)


def _zone(zone):
    return (RADII > zone[0]) & (RADII < zone[1])


# ------------------------------------------------------------------------------------------------
# From a linear stack to light around the Sun
# ------------------------------------------------------------------------------------------------
def unroll_light(rgb, frame: SolarFrame, *, valid=None, smooth_rsun: float = SMOOTH_RSUN, r_max: float = 2.2) -> np.ndarray:
    """Linear RGB stack → ``light`` ``(3, n_pa, n_r)`` around the Sun, float32, NaN without data.

    ``rgb`` is ``(H, W, 3)``, linear, in any unit, **before** any curve, saturation or detail filter. ``frame`` is a
    :class:`ael.coronagraph.SolarFrame` (solar north, not celestial north). The same gaussian for the three channels,
    counting only observed pixels; a sample whose surroundings are not observed is left without a value. Radii beyond
    ``r_max`` are not sampled.
    """
    a = np.asarray(rgb)
    if a.ndim != 3 or a.shape[2] != 3:
        raise ValueError("the colour needs a linear (H, W, 3) image")
    if a.dtype.kind in "ui":
        a = a.astype(np.float32)
    ok = np.isfinite(a).all(2) & (a > 0).all(2)
    if valid is not None:
        v = np.asarray(valid, bool)
        if v.shape != ok.shape:
            raise ValueError("valid mask does not match the image")
        ok &= v
    keep = RADII <= r_max
    x, y = frame.to_pixels(RADII[keep][None, :], PA[:, None])
    s = float(smooth_rsun) * frame.rsun_px
    pad = int(6 * s) + 4
    y0, y1 = max(0, int(y.min()) - pad), min(ok.shape[0], int(y.max()) + pad + 2)
    x0, x1 = max(0, int(x.min()) - pad), min(ok.shape[1], int(x.max()) + pad + 2)
    if y1 <= y0 or x1 <= x0:
        raise ValueError("the Sun is outside the image: check the geometry")
    ok = ok[y0:y1, x0:x1]
    cover = nd.gaussian_filter(ok.astype(np.float32), s)
    at = [np.ravel(y - y0), np.ravel(x - x0)]
    out = np.full((3, N_PA, RADII.size), np.nan, np.float32)
    for c in range(3):
        plane = np.where(ok, a[y0:y1, x0:x1, c], 0).astype(np.float32)
        plane = np.where(cover > .97, nd.gaussian_filter(plane, s) / np.maximum(cover, 1e-6), np.nan)
        out[c][:, keep] = nd.map_coordinates(plane, at, order=1, mode="constant", cval=np.nan, prefilter=False
                                             ).reshape(x.shape)
    return out


def _check_light(light):
    a = np.asarray(light)
    if a.shape != (3, N_PA, RADII.size):
        raise ValueError(f"light must be (3, {N_PA}, {RADII.size}), got {a.shape}")
    return a


def hydrogen_mask(light, limit: float = 1.06) -> np.ndarray:
    """Where the red is more than ``limit`` times what is usual on that ring: prominences and chromosphere, not corona."""
    a = _check_light(light)
    with _quiet():
        q = a[0] / a[1]
        q = q / np.nanmedian(q, 0)
    m = np.nan_to_num(q, nan=1.0) > limit
    return nd.binary_dilation(np.pad(m, ((40, 40), (0, 0)), "wrap"), np.ones((13, 9)))[40:-40]


# ------------------------------------------------------------------------------------------------
# The three channels on top of one another
# ------------------------------------------------------------------------------------------------
def _displacements(l):
    """What a displacement to the solar north and east, a scale and a blur do to ``l`` (ln of the light), to first order."""
    r, t = RADII[None], np.radians(PA)[:, None]
    k = np.isfinite(l)
    f = np.where(k, l, np.nanmedian(l, 0)[None])
    dr = np.gradient(f, _DR, axis=1)
    dt = (np.roll(f, -1, 0) - np.roll(f, 1, 0)) / (2 * _DPA) / r
    lap = (np.gradient(dr, _DR, axis=1) + dr / r + (np.roll(f, -1, 0) - 2 * f + np.roll(f, 1, 0)) / _DPA ** 2 / r ** 2
           + dr ** 2 + dt ** 2)
    c, s = np.cos(t), np.sin(t)
    return [np.where(k, v, np.nan) for v in (c * dr - s * dt, s * dr + c * dt, r * dr, lap)]


def align_channels(light, hydrogen=None, *, zone=(1.08, 1.65), band=VIEW_BAND) -> tuple[np.ndarray, dict]:
    """``ln`` of the light with red and blue brought onto the green, and the coefficients found.

    Four numbers per channel for the whole corona (displacement north, displacement east, scale, blur), in solar radii,
    fitted with the camera's own light inside a band of angles. ``{"R": [north, east, scale, blur], "B": [...]}``.
    """
    a = _check_light(light)
    h = hydrogen_mask(a) if hydrogen is None else hydrogen
    with _quiet():
        l = np.log(np.where(h, np.nan, a))
        zr = _zone(zone)
        D = _displacements(l[1])
        F = [_band(d, *band)[:, zr] for d in D]
        lb = l[1] - np.nanmean(l[1], 0)
        curve = [_band(lb ** p, *band)[:, zr] for p in (1, 2, 3)]
        out, coef = [None, l[1], None], {}
        for q in (0, 2):
            y = _band(l[q] - l[1], *band)[:, zr]
            X = F + curve
            k = np.all([np.isfinite(v) for v in X + [y]], 0)
            if k.sum() < 5000:
                raise ValueError("too little corona between "
                                 f"{zone[0]:g} and {zone[1]:g} solar radii to align the channels of this image")
            w = np.broadcast_to(1 / (np.nanstd(y, 0) + 1e-9), y.shape)
            A = np.stack([(v * w)[k] for v in X], 1)
            s = A.std(0)
            c = np.linalg.lstsq(A / s, (y * w)[k], rcond=None)[0] / s
            out[q] = l[q] - sum(ci * d for ci, d in zip(c[:4], D))
            coef["RGB"[q]] = [float(v) for v in c[:4]]
    return np.stack(out), coef


def channel_shift(rgb, frame: SolarFrame, *, valid=None) -> dict:
    """How far the red and the blue image lie from the green one, in pixels ``(dx, dy)`` of the image.

    A low Sun displaces the colours (the air refracts blue more than red), and so do many lenses. A positive ``dx`` for the
    red means that the red image lies to the right of the green. Measured on the corona between 1.08 and 1.65 solar radii.
    :func:`align_channels` already removes it from the maps; in a finished picture it is what draws blue and orange edges
    on the fine threads, and there it is cured where each RAW is read, **before** the colour matrix, which multiplies it.
    """
    _, coef = align_channels(unroll_light(rgb, frame, valid=valid, r_max=1.8))
    out = {}
    for c in "RB":
        north, east = coef[c][:2]
        out[c] = [float(-(north * frame.M[i, 0] + east * frame.M[i, 1])) for i in (0, 1)]
    out["coefficients_rsun"] = coef
    return out


# ------------------------------------------------------------------------------------------------
# The two residues of colour
# ------------------------------------------------------------------------------------------------
def _free_curve(lb, n=9):
    """The brightness of each ring as ``n`` triangular functions: a curve of any shape, not a polynomial."""
    o = np.full((n,) + lb.shape, np.nan)
    for c in range(lb.shape[1]):
        v = lb[:, c]
        k = np.isfinite(v)
        if k.sum() < 200:
            continue
        q = np.quantile(v[k], np.linspace(.01, .99, n))
        q = np.maximum.accumulate(q + np.arange(n) * 1e-9)
        for i in range(n):
            e = np.zeros(n)
            e[i] = 1
            o[i, k, c] = np.interp(v[k], q, e)
    return list(o)


def _brightness_terms(l, zr, band):
    """Everything the brightness can do to a colour: its curve, slopes, curvatures, and a tilt; inside the band."""
    lb = l - np.nanmean(l, 0)
    k = np.isfinite(l)
    f = _pa(np.where(k, l, np.nanmedian(l, 0)[None]), 2)
    dt, dr = np.gradient(f, axis=0), np.gradient(_rad(f, 1), axis=1)
    north, east = np.cos(np.radians(PA))[:, None], np.sin(np.radians(PA))[:, None]
    terms = _free_curve(lb) + [dt, dr, np.gradient(dt, axis=0), np.gradient(dr, axis=1), dt ** 2, dr ** 2, lb * dr,
                               lb * north, lb * east]
    return [_band(np.where(k, t, np.nan), *band)[:, zr] for t in terms]


def _orthonormal(terms, ok):
    Q = []
    for c in range(ok.shape[1]):
        k = ok[:, c]
        if k.sum() < 250:
            Q.append(None)
            continue
        X = np.stack([np.ones(N_PA)] + [np.nan_to_num(b[:, c]) for b in terms], 1) * k[:, None]
        U, s, _ = np.linalg.svd(X / (np.linalg.norm(X, axis=0) + 1e-12), full_matrices=False)
        Q.append(U[:, s > 1e-3 * s[0]])
    return Q


def _without(y, Q, ok):
    """Ring by ring, ``y`` minus its projection on ``Q``."""
    o = np.full_like(y, np.nan, dtype="f8")
    for c, q in enumerate(Q):
        if q is None:
            continue
        v = np.nan_to_num(y[:, c]) * ok[:, c]
        o[:, c] = np.where(ok[:, c], v - q @ (q.T @ v), np.nan)
    return o


@dataclass
class ColourMap:
    """Residues of colour on one zone, ``(n_pa, rings of the zone)``, as a fraction of the light."""

    hot: np.ndarray                      # greener than the brightness explains (the green line, about 2 million degrees)
    cold: np.ndarray                     # redder than the brightness explains (the red line, about 1 million degrees)
    ok: np.ndarray
    zone: tuple
    band: tuple
    basis: list = field(repr=False, default_factory=list)
    terms: np.ndarray | None = field(repr=False, default=None)      # what the brightness explains, before it is orthonormal
    channels_rsun: dict = field(default_factory=dict)
    red_in_green: float = float("nan")   # part of the red residue taken out of the green one, by minimum variance
    green_in_red: float = float("nan")

    @property
    def radii(self) -> np.ndarray:
        return RADII[_zone(self.zone)]


def colour_map(light, *, hydrogen=None, zone=ZONES[0], band=BAND) -> ColourMap:
    """The frozen recipe on one camera. ``hydrogen``: one mask for all the cameras that will be added or compared."""
    a = _check_light(light)
    h = hydrogen_mask(a) if hydrogen is None else np.asarray(hydrogen, bool)
    zr = _zone(zone)
    with _quiet():
        l, coef = align_channels(a, h)
        terms = _brightness_terms(l[1], zr, band)
        green = _band(l[1] - l[2], *band)[:, zr]
        red = _band(l[0] - l[2], *band)[:, zr]
        ok = np.all([np.isfinite(v) for v in terms + [green, red]], 0)
        Q = _orthonormal(terms, ok)
        ok = ok & np.array([q is not None for q in Q])[None]
        if ok.sum() < 5000:
            raise ValueError(f"too little corona between {zone[0]:g} and {zone[1]:g} solar radii in this image")
        green, red = _without(green, Q, ok), _without(red, Q, ok)
        k = np.isfinite(green + red)
        cross = float((green[k] * red[k]).sum())
        x, y = cross / float((red[k] ** 2).sum()), cross / float((green[k] ** 2).sum())
    return ColourMap(hot=green - x * red, cold=red - y * green, ok=ok, zone=tuple(zone), band=tuple(band), basis=Q,
                     terms=np.asarray(terms, np.float32), channels_rsun=coef, red_in_green=x, green_in_red=y)


def red_alone(light, *, hydrogen=None, zone=ZONES[0], band=BAND) -> ColourMap:
    """The cold map made **without the green anywhere**: red against blue, with the brightness of those two channels.

    The cold map of :func:`colour_map` is the red residue minus a part of the green one. If the red carried nothing, it
    would be the hot map upside down, and it could still resemble a satellite of the cold corona. This one cannot: when it
    follows that satellite too, the red carries its own light. Both residues of the result are the same one.
    """
    a = _check_light(light).astype("f8")
    h = hydrogen_mask(a) if hydrogen is None else np.asarray(hydrogen, bool)
    zr = _zone(zone)
    with _quiet():
        l, coef = align_channels(np.stack([a[0], np.sqrt(a[0] * a[2]), a[2]]), h)
        terms = _brightness_terms(l[1], zr, band)
        red = _band(l[0] - l[2], *band)[:, zr]
        ok = np.all([np.isfinite(v) for v in terms + [red]], 0)
        Q = _orthonormal(terms, ok)
        ok = ok & np.array([q is not None for q in Q])[None]
        if ok.sum() < 5000:
            raise ValueError(f"too little corona between {zone[0]:g} and {zone[1]:g} solar radii in this image")
        red = _without(red, Q, ok)
    return ColourMap(hot=red, cold=red, ok=ok, zone=tuple(zone), band=tuple(band), basis=Q,
                     terms=np.asarray(terms, np.float32), channels_rsun=coef)


def combine(maps) -> ColourMap:
    """Weighted mean of several cameras, each ring with weights 1/variance; brightness taken out again from the result.

    The order of the cameras does not matter: what is taken out at the end is the mean brightness of all of them, and the
    result covers the points that at least half of them see. A ring that one camera does not have weighs nothing there.
    """
    maps = list(maps)
    if not maps:
        raise ValueError("no maps to combine")
    r = maps[0]
    if any(m.zone != r.zone or m.band != r.band for m in maps):
        raise ValueError("the maps must share zone and band")
    if any(m.terms is None for m in maps):
        raise ValueError("a map without its brightness terms cannot be combined: make it with colour_map")
    out = {}
    with _quiet():
        seen = sum(m.ok.astype(int) for m in maps)
        ok = 2 * seen >= len(maps)
        terms = sum(np.where(m.ok, m.terms, 0).astype("f8") for m in maps) / np.maximum(seen, 1)
        for name in ("hot", "cold"):
            E = [np.where(m.ok, getattr(m, name), np.nan) for m in maps]
            v = [np.nanvar(x, 0) for x in E]
            w = [np.where(q > 0, 1 / q, 0.0) for q in v]
            W = sum(np.where(np.isfinite(x), q, 0) for x, q in zip(E, w))
            out[name] = np.where(W > 0, sum(np.nan_to_num(x) * q for x, q in zip(E, w)) / np.maximum(W, 1e-12), np.nan)
            ok = ok & np.isfinite(out[name])
        Q = _orthonormal(terms, ok)
        ok = ok & np.array([q is not None for q in Q])[None]
        out = {name: _without(x, Q, ok) for name, x in out.items()}
    return ColourMap(**out, ok=ok, zone=r.zone, band=r.band, basis=Q, terms=terms.astype(np.float32))


# ------------------------------------------------------------------------------------------------
# The tests
# ------------------------------------------------------------------------------------------------
def _rotations(e, m: ColourMap, J):
    """Correlation of ``e`` with ``J`` at every rotation and mirror of ``J``, taking the brightness out of ``J`` each time."""
    ok = m.ok & np.isfinite(e)
    E = np.fft.rfft(np.where(ok, np.nan_to_num(e), 0), axis=0)
    K = np.fft.rfft(ok.astype("f8"), axis=0)
    total = np.nansum(np.where(ok, e, 0) ** 2)
    J = np.nan_to_num(J)
    J = J / (J.std(0) + 1e-12)
    out = []
    for j in (J, J[::-1]):
        F, F2 = np.fft.rfft(j, axis=0), np.fft.rfft(j ** 2, axis=0)
        cc = lambda X, Y: np.fft.irfft(X * np.conj(Y), n=N_PA, axis=0)
        num, den = cc(E, F).sum(1), cc(K, F2).sum(1)
        for c, q in enumerate(m.basis):
            if q is not None:
                den = den - (cc(np.fft.rfft(q, axis=0), F[:, c][:, None]) ** 2).sum(1)
        out.append(num / np.sqrt(np.maximum(den, 1e-9) * total))
    return np.array(out)


def compare(m: ColourMap, other, which: str = "hot") -> dict:
    """Does this map follow ``other``: a :func:`satellite_map`, or another :class:`ColourMap`?

    The null is every rotation of 10° or more, in steps of 0.25°, and every mirror image of ``other`` (2,801 in all), with
    the brightness taken out again at each. ``sigma`` is the correlation over the spread of that null, not a gaussian
    probability; ``chance`` the largest one that a wrong rotation gives; ``peak_deg`` how far towards the east this map is
    turned from ``other`` when they agree best (0 = the true position).
    """
    e = getattr(m, which)
    if isinstance(other, ColourMap):
        if other.zone != m.zone or other.band != m.band:
            raise ValueError("the maps must share zone and band")
        J = np.where(other.ok, np.nan_to_num(getattr(other, which)), 0)
    else:
        J = np.asarray(other)
    with _quiet():
        o = _rotations(e / (np.nanstd(e, 0) + 1e-12), m, J)
    null = np.r_[o[0][40:-39], o[1]]
    c = float(o[0][0])
    return dict(correlation=c, sigma=float(c / null.std()), chance=float(np.abs(null).max()),
                peak_deg=float((np.argmax(o[0]) + N_PA // 2) % N_PA - N_PA // 2) * .25)


def satellite_map(light, m: ColourMap, floor: float = 1e-4) -> np.ndarray:
    """An unrolled satellite image ``(n_pa, n_r)`` in the same band and zone as ``m``, ready for :func:`compare`."""
    a = np.asarray(light)
    if a.shape != (N_PA, RADII.size):
        raise ValueError(f"a satellite image must be unrolled on ({N_PA}, {RADII.size})")
    with _quiet():
        return _band(np.log(np.maximum(a, floor)), *m.band)[:, _zone(m.zone)]


def white_light(lights: dict, *, zone=ZONES[0], band=BAND) -> dict:
    """Which cameras see the same corona, decided with the green brightness alone. **Look at this before any colour.**

    For each camera: ``cover`` (part of the zone with data), ``agreement`` (correlation of its fine detail with the median
    of the others; only the largest group of cameras that agree among themselves counts as "the others", so that a wrong
    one does not spoil the right ones) and the rotation, tried all around and mirrored, at which it would agree best: when that is not zero,
    the solar north or the mirror state of that camera is wrong. ``valid`` needs ``cover`` ≥ 0.85 and ``agreement`` ≥ 0.80;
    with one camera it is ``None``: nothing to compare with.
    """
    zr = _zone(zone)
    with _quiet():
        B = {n: _band(np.log(_check_light(v)[1]), *band)[:, zr] for n, v in lights.items()}
        B = {n: b / np.nanstd(b, 0) for n, b in B.items()}
        cover = {n: float(np.isfinite(b).mean()) for n, b in B.items()}

        def agree(p, q):
            k = np.isfinite(p) & np.isfinite(q)
            return float(np.corrcoef(p[k], q[k])[0, 1]) if k.sum() > 1000 else 0.0

        able = [n for n in B if cover[n] >= MIN_COVER]
        friends = {n: [n] for n in able}
        for i, n in enumerate(able):
            for o in able[i + 1:]:
                if agree(B[n], B[o]) >= MIN_WHITE:
                    friends[n].append(o)
                    friends[o].append(n)
        group = max(friends.values(), key=len, default=[])
        group = group if len(group) > 1 else able
        out = {}
        for n, b in B.items():
            rec = dict(cover=cover[n], agreement=None, best_rotation_deg=None, mirrored=None, valid=None)
            others = [B[o] for o in group if o != n]
            if others:
                ref = np.nanmedian(others, 0)
                k = np.isfinite(b) & np.isfinite(ref)
                rec["agreement"] = agree(b, ref)
                best = []
                for mirrored, r in ((False, ref), (True, ref[::-1])):
                    cc = np.fft.irfft(np.fft.rfft(np.nan_to_num(b), axis=0) * np.conj(np.fft.rfft(np.nan_to_num(r), axis=0)),
                                      n=N_PA, axis=0).sum(1)
                    i = int(cc.argmax())
                    best.append((float(cc[i]), ((i + N_PA // 2) % N_PA - N_PA // 2) * .25, mirrored))
                if k.sum() > 1000:                                   # without data in common there is no rotation to report
                    rec["best_rotation_deg"], rec["mirrored"] = max(best)[1:]
                rec["valid"] = bool(rec["cover"] >= MIN_COVER and rec["agreement"] >= MIN_WHITE)
            out[n] = rec
    return out


def strength(m: ColourMap, satellite, which: str = "hot") -> float:
    """Part of the light, in %, that follows the satellite: what to compare between cameras (0.005 to 0.03 is usual in the
    camera's own colours)."""
    with _quiet():
        t = _without(np.nan_to_num(satellite), m.basis, m.ok)
        t = t / np.nanstd(t, 0)
        return 100 * float(np.nanmean(np.where(m.ok, getattr(m, which) * t, np.nan)))


def false_colours(lights: dict, maps: dict, *, hydrogen, satellites: dict | None = None, draws: int = 8, seed: int = 0) -> dict:
    """What the recipe finds where there is **no** iron: colours made only from the green brightness of each camera.

    Each draw gives every channel its own tone curve and vignetting, the displacements that were really measured (shuffled
    among the cameras) and noise (after the band filter, about half of the real one), and runs the whole recipe again. Returns the largest |correlation| with the
    satellites and between the two halves of the cameras: a real result must be well above both.
    """
    names = list(maps)
    any_map = maps[names[0]]
    th = np.radians(PA)[:, None]
    out = {w: dict(satellite=0.0, halves=0.0) for w in ("hot", "cold")}
    base = {}
    with _quiet():
        for n in names:
            l = np.log(np.asarray(lights[n])[1])
            base[n] = (l, l - np.nanmean(l, 0), _displacements(l))
        for i in range(int(draws)):
            rng = np.random.default_rng(1000 + int(seed) + i)
            order = rng.permutation(len(names))
            fake = {}
            for j, n in enumerate(names):
                l, d, D = base[n]
                chans = [None, np.asarray(lights[n])[1], None]
                for q, c, noise in ((0, "R", maps[n].cold), (2, "B", maps[n].hot)):
                    f = l + rng.normal(0, .03) * d + rng.normal(0, .02) * d ** 2
                    f = f + sum(c_ * x for c_, x in zip(maps[names[order[j]]].channels_rsun[c], D))
                    f = f + rng.normal(0, .02) * RADII[None] * np.cos(th + rng.uniform(0, 2 * np.pi))
                    w = nd.gaussian_filter(rng.normal(size=l.shape), (3, 2))
                    chans[q] = np.exp(f + w / w.std() * np.nanstd(noise))
                fake[n] = colour_map(np.stack(chans), hydrogen=hydrogen, zone=any_map.zone, band=any_map.band)
            total = combine(fake.values())
            halves = [combine([fake[n] for n in names[k::2]]) for k in (0, 1)] if len(names) > 1 else None
            for w in out:
                if satellites and satellites.get(w) is not None:
                    out[w]["satellite"] = max(out[w]["satellite"], abs(compare(total, satellites[w], w)["correlation"]))
                if halves:
                    out[w]["halves"] = max(out[w]["halves"], abs(compare(halves[0], halves[1], w)["correlation"]))
    return dict(out, draws=int(draws))


def inject(rgb, frame: SolarFrame, pattern, percent: float, *, channel: int = 1) -> np.ndarray:
    """A copy of a linear stack with a known ``pattern`` ``(n_pa, n_r)`` of unit spread added to one channel.

    To answer "is it my camera or my processing?": put there a satellite image turned by 75°, on the whole grid, with the strength that another
    camera shows, run the recipe and look for it at 75°. If it comes back, the processing keeps the signal.
    """
    a = np.array(rgb, np.float32, copy=True)
    r, pa = frame.solar_maps(a.shape[:2])
    p = np.nan_to_num(np.asarray(pattern, np.float64))
    if p.shape != (N_PA, RADII.size):
        raise ValueError(f"the pattern must cover the whole grid ({N_PA}, {RADII.size}); a satellite_map covers only its "
                         "zone: put it into np.zeros((1440, RADII.size)) at the columns of that zone")
    p = np.concatenate([p, p[:1]])
    v = nd.map_coordinates(p, [pa / (360.0 / N_PA), (r - RADII[0]) / _DR], order=1, mode="constant", cval=0.0,
                           prefilter=False)
    a[..., channel] *= (1 + percent / 100 * v).astype(np.float32)
    return a


# ------------------------------------------------------------------------------------------------
# The picture
# ------------------------------------------------------------------------------------------------
def _smooth_view(v, a=5, b=5):
    k = np.isfinite(v)
    w = _rad(_pa(k.astype("f8"), a), b)
    s = np.where(k, _rad(_pa(np.where(k, v, 0), a), b) / np.maximum(w, 1e-3), np.nan)
    return s / (1.4826 * np.nanmedian(np.abs(s), 0) + 1e-12)


def _on_grid(pieces):
    """Zones ``[(zone, map), ...]`` on the whole grid of radii; NaN on the rings that no zone covers."""
    out = np.full((N_PA, RADII.size), np.nan)
    for zone, v in pieces:
        out[:, _zone(zone)] = v
    return out


def view(maps, which: str = "hot") -> tuple[np.ndarray, np.ndarray]:
    """What the picture shows, on the whole grid ``(n_pa, n_r)``: the sum of the cameras in units of its usual size, and
    the smaller of the two halves of the cameras (with two cameras, the smaller of the two).

    ``maps`` is a list of :class:`ColourMap` of one zone, or a list of such lists, one per zone.
    """
    zones = [maps] if isinstance(maps[0], ColourMap) else list(maps)
    total, both = [], []
    with _quiet():
        for m in zones:
            halves = [combine(m[k::2]) if len(m[k::2]) > 1 else m[k] for k in (0, 1)] if len(m) > 1 else [m[0]]
            total.append((m[0].zone, _smooth_view(getattr(combine(m), which))))
            both.append((m[0].zone, np.min([_smooth_view(np.where(x.ok, getattr(x, which), np.nan)) for x in halves], 0)))
    return _on_grid(total), _on_grid(both)


def _on_plane(z, r, pa):
    """A map of the whole grid at the points ``(r, pa)``, and which of them have data around."""
    k = np.isfinite(z)
    pad = lambda q: np.concatenate([q[-4:], q, q[:4]])
    at = [np.ravel(pa) / (360.0 / N_PA) + 4, (np.ravel(r) - RADII[0]) / _DR]
    v = nd.map_coordinates(pad(np.where(k, z, 0)), at, order=1, mode="constant", cval=0.0, prefilter=False)
    m = nd.map_coordinates(pad(k.astype("f8")), at, order=1, mode="constant", cval=0.0, prefilter=False)
    return (v / np.maximum(m, 1e-3)).reshape(np.shape(r)), (m > .98).reshape(np.shape(r))


COLOURS = dict(hot=(1.75, .62, .10), cold=(.25, .75, 1.75))


def paint(picture, frame: SolarFrame, total, both, *, colour=COLOURS["hot"], agree: float = .2) -> np.ndarray:
    """The map over a finished picture, float RGB in 0–1. Painted only where the two halves of the cameras agree
    (``both`` > ``agree``) and the sum is strong; the picture is not changed anywhere else. ``total`` and ``both`` are
    those of :func:`view`."""
    im = np.asarray(picture, np.float32)
    if im.ndim != 3 or im.shape[2] < 3:
        raise ValueError("the picture must be RGB")
    im = im[..., :3]
    with _quiet():
        z = np.where(np.isfinite(total), np.where(both > agree, total, 0), np.nan)
    rings = np.flatnonzero(np.isfinite(z).any(0))
    out = im.copy()
    if not rings.size:
        return out
    r, pa = frame.solar_maps(im.shape[:2])
    box = (r > RADII[rings[0]] - _DR) & (r < RADII[rings[-1]] + _DR)
    v, seen = _on_plane(z, r[box], pa[box])
    a = np.where(seen, v, 0)
    a = (np.clip((a - .8) / 1.4, 0, 1) * .72)[:, None].astype(np.float32)
    light = im[box].mean(1, keepdims=True)
    out[box] = im[box] * (1 - a) + a * np.asarray(colour, np.float32) * np.clip(light * 1.15, .1, 1)
    return np.clip(out, 0, 1)


def sheet(columns, *, size: int = 900, r_max: float | None = None) -> np.ndarray:
    """Maps side by side around the Sun, solar north up and east to the left, uint8 RGB.

    ``columns`` is a list of ``(title, map on the whole grid, (r, g, b))``. Dark grey: no data.
    """
    from PIL import Image, ImageDraw
    from .annotate import _font
    rings = np.flatnonzero(np.any([np.isfinite(z).any(0) for _, z, _ in columns], 0))
    if not rings.size:
        raise ValueError("nothing to draw")
    R = (r_max or RADII[rings[-1]]) * 1.03
    g = ((np.arange(size) + .5) / size * 2 - 1) * R
    x, y = np.meshgrid(g, g)
    r, pa = np.hypot(x, y), np.degrees(np.arctan2(-x, -y)) % 360
    tiles = []
    for _, z, colour in columns:
        v, seen = _on_plane(z, r, pa)
        t = np.clip(.5 + .5 * np.tanh(v / 2.2) * 1.05, 0, 1) ** 1.4
        tiles.append(np.where(seen[..., None], t[..., None] * np.array(colour), .03))
    head = max(40, size // 16)
    canvas = Image.new("RGB", (size * len(columns), size + head), (8, 8, 8))
    canvas.paste(Image.fromarray((np.clip(np.concatenate(tiles, 1), 0, 1) * 255).astype(np.uint8)), (0, head))
    d = ImageDraw.Draw(canvas)
    for i, (title, *_) in enumerate(columns):
        d.text((size * i + size // 2, head // 2), title, font=_font(head // 2), fill=(235, 235, 235), anchor="mm")
    return np.asarray(canvas)


# ------------------------------------------------------------------------------------------------
# Files
# ------------------------------------------------------------------------------------------------
def solar_p_angle_deg(utc: str | _dt.datetime) -> float:
    """Position angle of solar north from celestial north (Meeus, *Astronomical Algorithms*, ch. 29), about 0.02° accurate."""
    t = utc if isinstance(utc, _dt.datetime) else _dt.datetime.fromisoformat(str(utc).replace("Z", "+00:00"))
    if t.tzinfo is not None:
        t = t.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    jd = (t - _dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400 + 2451545.0
    T = (jd - 2451545.0) / 36525
    M = math.radians(357.52911 + 35999.05029 * T)
    centre = 1.914602 * math.sin(M) + .019993 * math.sin(2 * M) + .000289 * math.sin(3 * M)
    lon = math.radians(280.46646 + 36000.76983 * T + centre - .00569)
    eps = math.radians(23.439291 - .0130042 * T)
    K = math.radians(73.6667 + 1.3958333 * (jd - 2396758) / 36525)
    I = math.radians(7.25)
    return math.degrees(math.atan(-math.cos(lon) * math.tan(eps)) + math.atan(-math.cos(lon - K) * math.tan(I)))


_ABOUT = ("eclipse", "camera", "optics", "modified", "frames", "exposures_s", "author", "licence", "note")


def save_measurement(path, light, about: dict | None = None) -> Path:
    """The file to share: the corona unrolled between 1.035 and 2.2 solar radii, smoothed, and what ``about`` says.

    It carries no photograph, no EXIF, no place and no time: only what is written in ``about`` (``eclipse``, ``camera``,
    ``optics``, ``modified``, ``frames``, ``exposures_s``, ``author``, ``licence``, ``note``).
    """
    from . import __version__
    a = _check_light(light).astype(np.float32)
    about = dict(about or {})
    if set(about) - set(_ABOUT):
        raise ValueError(f"unknown keys in 'about': {sorted(set(about) - set(_ABOUT))}")
    keep = RADII <= 2.2
    p = Path(path)
    if p.suffix.lower() != ".npz":                # numpy adds it, and what is checked below must be the file that is written
        p = p.with_name(p.name + ".npz")
    if p.exists():
        raise FileExistsError(f"{p} already exists")
    meta = dict(format="ael-colour-1", library=f"ael {__version__}", pa_step_deg=360.0 / N_PA, pa_zero="solar north, through east",
                smooth_rsun=SMOOTH_RSUN, about=about)
    np.savez_compressed(p, light=a[..., keep], radii_rsun=RADII[keep], meta=json.dumps(meta, ensure_ascii=False))
    return p


def load_measurement(path) -> tuple[np.ndarray, dict]:
    """``light`` and its metadata from a file of :func:`save_measurement`. Nothing in the file is executed."""
    bad = f"{path} is not a colour measurement of ael, or its download is incomplete"
    try:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > 64 * 2 ** 20:          # a true one is about 5 MB
                raise ValueError(f"{path}: far larger than a colour measurement; it was not opened")
        with np.load(path, allow_pickle=False) as z:
            if not {"light", "radii_rsun", "meta"} <= set(z.files):
                raise ValueError(bad)
            light, r, meta = z["light"], z["radii_rsun"], json.loads(str(z["meta"]))
    except (zipfile.BadZipFile, EOFError, json.JSONDecodeError) as e:
        raise ValueError(bad) from e
    if not isinstance(meta, dict) or not isinstance(meta.get("about", {}), dict):
        raise ValueError(bad)
    if meta.get("format") != "ael-colour-1" or light.ndim != 3 or light.shape[:2] != (3, N_PA) or light.shape[2] != r.size \
            or r.size > RADII.size or not np.allclose(r, RADII[:r.size], atol=1e-6):
        raise ValueError(f"{path}: unknown format or grid")
    out = np.full((3, N_PA, RADII.size), np.nan, np.float32)
    out[..., :r.size] = light
    return out, meta


def read_satellite(paths, *, hdu=None, smooth_px: float = .8, rsun_arcsec=None) -> np.ndarray:
    """One or more FITS images of one satellite channel (AIA, SUVI, SWAP…), unrolled in solar coordinates.

    The frame comes from the header. Each image is divided by its ``EXPTIME``; those exposed for less than half of the
    longest one are left out (SUVI level 1b alternates 1 s with a few milliseconds, which only show the disc). With three
    images or more the result is their median, which removes the hits of particles; with two, the mean. Pixels that are
    exactly zero (the empty corners of a rotated SUVI composite) are missing data, and what touches them stays ``NaN``.
    """
    from astropy.io import fits
    from astropy.utils.exceptions import AstropyWarning
    from .coronagraph import _fits_hdu
    read = []
    for p in ([paths] if isinstance(paths, (str, Path)) else list(paths)):
        try:
            with warnings.catch_warnings(), fits.open(p) as hl:
                warnings.simplefilter("ignore", AstropyWarning)                # cards that astropy rewrites by itself
                h = _fits_hdu(hl, hdu)
                d, head = np.asarray(h.data, np.float32), h.header
                if d.ndim != 2:
                    raise ValueError("expected one 2-D image")
                frame = SolarFrame.from_wcs_header(head, rsun_arcsec_=rsun_arcsec)
                seconds = float(head.get("EXPTIME") or 0)
        except (OSError, TypeError, ValueError) as e:
            raise ValueError(f"{p}: cannot be read as a satellite image ({e})") from e
        read.append((d, frame, seconds))
    if not read:
        raise ValueError("no satellite image given")
    longest = max(t for *_, t in read)
    out = []
    for d, frame, t in read:
        if t < .5 * longest:
            continue
        hole = nd.binary_opening(~np.isfinite(d) | (d == 0), np.ones((5, 5)))       # a lone zero is a dark pixel
        d = nd.gaussian_filter(np.where(hole, 0, np.nan_to_num(d)), smooth_px) / (t if t > 0 else 1.0)
        x, y = frame.to_pixels(RADII[None, :], PA[:, None])
        at = [np.ravel(y), np.ravel(x)]
        v = nd.map_coordinates(d, at, order=1, mode="constant", cval=np.nan, prefilter=False)
        if hole.any():
            near = nd.binary_dilation(hole, np.ones((3, 3)), iterations=int(math.ceil(3 * smooth_px)))
            v[nd.map_coordinates(near.astype(np.float32), at, order=1, mode="constant", cval=1.0, prefilter=False) > 0] = np.nan
        out.append(v.reshape(x.shape))
    return (np.median(out, 0) if len(out) > 2 else np.mean(out, 0)).astype(np.float32)


# ------------------------------------------------------------------------------------------------
# ``ael colour``
# ------------------------------------------------------------------------------------------------
def judge(*, satellite=None, other=None, cameras=None, halves=None, false=None, alone=None) -> tuple[str, list]:
    """Verdict on one line and zone, and what is missing for a PASS.

    ``satellite``, ``other`` (the same channel at another eclipse) and ``cameras`` (one half against the other) are results
    of :func:`compare`, and ``halves`` those of each half of the cameras alone against the satellite; ``false`` is the
    largest correlation that brightness alone gave (:func:`false_colours`). ``alone``, for the cold line, is the result of
    :func:`red_alone` against the satellite.

    * ``PASS``: every check done and passed.
    * ``CANDIDATE``: it follows the satellite, but the cameras do not confirm one another yet, or a check is missing; or the
      cameras agree and there is no satellite.
    * ``NOT SEEN``: it does not follow the satellite, or a control failed.
    * ``NOT JUDGED``: nothing to compare with.
    """
    seen = lambda q: q["sigma"] >= PASS_SIGMA and q["correlation"] > q["chance"] and abs(q["peak_deg"]) <= PEAK_DEG
    why = []
    if satellite is None and cameras is None:
        return "NOT JUDGED", ["one camera and no satellite: nothing to compare with"]
    if satellite is not None and not seen(satellite):
        why.append(f"satellite: {satellite['sigma']:.1f} sigma, best at {satellite['peak_deg']:+.2f} deg "
                   f"(needs {PASS_SIGMA:g} sigma, above chance, within {PEAK_DEG:g} deg)")
        return "NOT SEEN", why
    failed = False
    if other is not None and not math.isfinite(other["sigma"]):         # a blank image is not a control
        other = None
    if other is not None and other["sigma"] >= OTHER_SIGMA:
        failed = True
        why.append(f"it also follows the satellite of another eclipse ({other['sigma']:.1f} sigma)")
    reference = satellite if satellite is not None else cameras
    if false is not None and reference["correlation"] <= FALSE_FACTOR * false:
        failed = True
        why.append(f"brightness alone already gives {false:.2f} of the {reference['correlation']:.2f}")
    if failed:
        return "NOT SEEN", why
    if satellite is None and not seen(cameras):
        return "NOT SEEN", [f"the cameras do not agree ({cameras['sigma']:.1f} sigma)"]
    if satellite is None:
        why.append("no satellite image to compare with")
    if satellite is not None and other is None:
        why.append("not tested against another eclipse")
    if false is None:
        why.append("not tested with false colours")
    if cameras is None:
        why.append("one camera only: another one has to confirm it")
    elif not seen(cameras):
        why.append(f"the cameras do not confirm one another yet ({cameras['sigma']:.1f} sigma, needs {PASS_SIGMA:g})")
    if satellite is not None and cameras is not None and not halves:
        why.append("the two halves of the cameras were not tested alone against the satellite")
    if satellite is not None and alone is not None and not (alone["sigma"] >= HALF_SIGMA and abs(alone["peak_deg"]) <= PEAK_DEG):
        why.append(f"the red without the green does not follow the satellite ({alone['sigma']:.1f} sigma, needs {HALF_SIGMA:g}): "
                   "this map may be the hot one upside down")
    weak = [h for h in halves or [] if not h["sigma"] >= HALF_SIGMA or abs(h["peak_deg"]) > PEAK_DEG]
    if satellite is not None and weak:
        why.append("one half of the cameras alone does not follow the satellite "
                   f"({', '.join(format(h['sigma'], '.1f') for h in halves)} sigma, each needs {HALF_SIGMA:g})")
    return ("CANDIDATE", why) if why else ("PASS", [])


_TOP = {"cameras", "satellites", "picture", "false_draws", "share", "_comment"}
_CAMERA = {"name", "image", "frame", "valid", "about", "measurement", "_comment"}
_SATELLITE = {"name", "line", "zone", "images", "other", "hdu", "rsun_arcsec", "other_rsun_arcsec", "_comment"}
_PICTURE = {"image", "frame", "lines", "_comment"}
_LINES = dict(hot="Fe XIV, green, about 2 million degrees", cold="Fe X, red, about 1 million degrees")


def _checked(obj, allowed, label, needs=()):
    if not isinstance(obj, dict) or set(obj) - allowed:
        raise ValueError(f"{label}: unknown keys {sorted(set(obj) - allowed) if isinstance(obj, dict) else obj!r}")
    for k in needs:
        if k not in obj:
            raise ValueError(f"{label}: missing {k!r} (nothing is assumed)")
    return obj


def _frame(spec, root, path, shape):
    """The frame of ``ael coronagraph``, where ``"utc"`` may stand for ``"p_angle_deg"``."""
    from .coronagraph import _frame_from_spec
    if isinstance(spec, dict) and "geometry" in spec and "utc" in spec:
        if "p_angle_deg" in spec:
            raise ValueError("give utc or p_angle_deg, not both")
        spec = dict({k: v for k, v in spec.items() if k != "utc"}, p_angle_deg=solar_p_angle_deg(spec["utc"]))
    return _frame_from_spec(spec, root, path, None, shape)


def _load_rgb(path):
    from . import io as aio
    if Path(path).suffix.lower() in (".jpg", ".jpeg", ".png"):
        raise ValueError(f"{path}: a finished picture does not carry this signal; give the linear stack")
    a = np.asarray(aio.load_array(path, mmap=True))
    if a.ndim == 3 and a.shape[0] == 3 and a.shape[2] != 3:
        a = np.moveaxis(a, 0, 2)
    if a.ndim != 3 or a.shape[2] not in (3, 4):
        raise ValueError(f"{path}: the colour needs a linear RGB stack, (H, W, 3) or with alpha; this one is {a.shape}")
    alpha = a[..., 3] if a.shape[2] == 4 else None
    if alpha is None:
        return a, None
    return a[..., :3], np.asarray(alpha) > (.99 * np.iinfo(alpha.dtype).max if alpha.dtype.kind in "ui" else .99)


def colour_from_config(config_path, out_dir, *, progress=print) -> dict:
    """``ael colour``: linear stacks (or measurements shared by others) → maps of the hot and the cold corona, judged.

    See ``examples/colour_config_template.json`` and ``docs/COLOUR.md``. Everything is read and checked before the output
    directory is made. Writes ``colour.json`` (numbers, verdicts and what is missing), ``maps.npz``, one ``sheet_*.png``
    per line (brightness, colour, satellite), ``painted.jpg`` when there is a ``picture``, ``measurements/`` when
    ``share`` is true, and ``receipt.json``.
    """
    from . import CREDIT, __version__, io as aio
    from .coronagraph import _json_safe

    path = Path(config_path).resolve()
    root = path.parent
    cfg = _checked(json.loads(path.read_text(encoding="utf-8-sig")), _TOP, "recipe", ["cameras"])
    out = Path(out_dir).resolve()
    if out.exists():
        raise FileExistsError(f"output directory already exists: {out} (nothing is overwritten)")
    inputs = {"recipe": str(path)}

    def resolve(v, label):
        if not isinstance(v, str) or not v:
            raise ValueError(f"{label}: a file name is needed, not {v!r}")
        q = Path(v).expanduser()
        q = q if q.is_absolute() else root / q
        if not q.is_file():
            raise ValueError(f"{label}: file not found: {q}")
        inputs[f"{label} ({q.name})"] = str(q)
        return q

    if not isinstance(cfg["cameras"], list) or not cfg["cameras"]:
        raise ValueError("cameras must be a non-empty list")
    share = cfg.get("share", False)
    draws = cfg.get("false_draws", 8)
    if not isinstance(share, bool) or not isinstance(draws, int) or isinstance(draws, bool) or draws < 0:
        raise ValueError("share is true or false; false_draws is a whole number")

    # --- the satellites first: they are small, and a wrong recipe should fail soon
    tests = []
    for i, s in enumerate(cfg.get("satellites", [])):
        label = f"satellites[{i}]"
        _checked(s, _SATELLITE, label, ["name", "line", "zone", "images"])
        if not isinstance(s["zone"], list) or not all(isinstance(v, (int, float)) for v in s["zone"]):
            raise ValueError(f"{label}: zone is [r1, r2], in solar radii")
        zone = tuple(float(v) for v in s["zone"])
        if s["line"] not in _LINES or len(zone) != 2 or not RADII[0] < zone[0] < zone[1] - .05 or zone[1] > 2.2:
            raise ValueError(f"{label}: line is 'hot' or 'cold', and zone is [r1, r2] within {RADII[0]:g} and 2.2 solar radii")
        if any(t["line"] == s["line"] and t["zone"] == zone for t in tests):
            raise ValueError(f"{label}: this line and zone are already compared with another satellite")
        files = {k: [resolve(v, f"{label}.{k}") for v in ([s[k]] if isinstance(s[k], str) else s[k])]
                 for k in ("images", "other") if s.get(k)}
        if "images" not in files:
            raise ValueError(f"{label}: no images")
        light = {k: read_satellite(v, hdu=s.get("hdu"), rsun_arcsec=s.get("rsun_arcsec" if k == "images" else "other_rsun_arcsec"))
                 for k, v in files.items()}
        for k, v in light.items():
            with _quiet():
                covered = float((v[:, _zone(zone)] > 1e-4).mean())       # the floor of satellite_map; NaN does not count
            if covered < MIN_SATELLITE:
                raise ValueError(f"{label}.{k}: the satellite covers {covered:.0%} of the zone; it must see {MIN_SATELLITE:.0%} "
                                 "(is one of the images blank, cut or damaged?)")
        if len(files["images"]) < 3:
            progress(f"{s['name']}: {len(files['images'])} satellite image{'s' if len(files['images']) > 1 else ''}; with three or "
                     "more, their median removes the hits of particles")
        tests.append(dict(name=str(s["name"]), line=s["line"], zone=zone, light=light))
    for line in set(_LINES) - {t["line"] for t in tests}:        # without a satellite the cameras still judge one another
        tests += [dict(name=None, line=line, zone=zone, light={}) for zone in ZONES]
    tests.sort(key=lambda t: (t["line"] != "hot", t["zone"]))

    # --- the cameras
    lights, about, picture = {}, {}, None
    for i, c in enumerate(cfg["cameras"]):
        label = f"cameras[{i}]"
        _checked(c, _CAMERA, label, ["name"])
        name = str(c["name"])
        if not name.strip() or name.lower() in {n.lower() for n in lights} or any(ch in '/\\:*?"<>|' for ch in name):
            raise ValueError(f"{label}: the name {name!r} is empty, repeated or cannot be a file name")
        if ("measurement" in c) == ("image" in c):
            raise ValueError(f"{label}: give an image with its frame, or a measurement")
        if "measurement" in c:
            if {"frame", "valid", "about"} & set(c):
                raise ValueError(f"{label}: a measurement already carries its frame and what is known about it")
            lights[name], meta = load_measurement(resolve(c["measurement"], label))
            about[name] = meta.get("about", {})
            continue
        if "frame" not in c:
            raise ValueError(f"{label}: missing 'frame' (nothing is assumed)")
        ip = resolve(c["image"], label)
        a, valid = _load_rgb(ip)
        if "valid" in c:
            v = np.asarray(aio.load_array(resolve(c["valid"], label + ".valid"))).astype(bool)
            valid = v if valid is None else valid & v
        frame, extra = _frame(c["frame"], root, ip, a.shape[:2])
        for e in extra:
            inputs[f"{label} ({e.name})"] = str(e)
        lights[name] = unroll_light(a, frame, valid=valid)
        about[name] = dict(c.get("about") or {})
        if set(about[name]) - set(_ABOUT):
            raise ValueError(f"{label}: unknown keys in 'about': {sorted(set(about[name]) - set(_ABOUT))}")
        progress(f"{name}: unrolled around the Sun (solar radius {frame.rsun_px:.1f} px)")
        about[name]["_rsun_px"], about[name]["_axes"] = frame.rsun_px, frame.M.tolist()
    known = list(lights)
    for i, a in enumerate(known):
        for b in known[i + 1:]:
            if np.array_equal(lights[a], lights[b], equal_nan=True):
                raise ValueError(f"cameras {a!r} and {b!r} are the same measurement: a camera cannot confirm itself")
    if cfg.get("picture"):
        p = _checked(cfg["picture"], _PICTURE, "picture", ["image", "frame"])
        from PIL import Image
        ip = resolve(p["image"], "picture")
        if ip.suffix.lower() in (".tif", ".tiff"):
            import tifffile
            pic = np.asarray(aio.load_array(ip))
            with tifffile.TiffFile(ip) as t:
                tag = t.pages[0].tags.get(34675)
                icc = bytes(tag.value) if tag is not None else None
        else:
            with Image.open(ip) as im:
                icc, pic = im.info.get("icc_profile"), np.asarray(im.convert("RGB"))
        if pic.ndim != 3 or pic.shape[2] < 3:
            raise ValueError(f"picture: expected RGB, got {pic.shape}")
        pic = pic[..., :3].astype(np.float32) / (np.iinfo(pic.dtype).max if pic.dtype.kind in "ui" else 1.0)
        frame, extra = _frame(p["frame"], root, ip, pic.shape[:2])
        for e in extra:
            inputs[f"picture ({e.name})"] = str(e)
        lines = p.get("lines", ["hot"])
        if not isinstance(lines, list) or set(lines) - set(_LINES):
            raise ValueError("picture.lines is a list with 'hot', 'cold' or both")
        picture = dict(image=pic, frame=frame, icc=icc, lines=lines)

    # --- white light decides who enters, before any colour
    zones = sorted({t["zone"] for t in tests})
    white, maps, hydrogen, enter = {}, {}, {}, {}
    for zone in zones:
        white[zone] = w = white_light(lights, zone=zone)
        enter[zone] = names = [n for n in lights if (w[n]["valid"] if w[n]["valid"] is not None else w[n]["cover"] >= MIN_COVER)]
        for n in lights:
            if n not in names:
                off, m = w[n]["best_rotation_deg"], w[n]["mirrored"]
                turn = ("" if not off and not m else "; it fits the others only as a mirror image: check 'mirrored'" if m else
                        f"; its position angles are {off:+.2f} deg off from those of the other"
                        + ("s: that is the error of its north" if len(lights) > 2 else ", and one of the two norths is wrong")
                        + " (subtract it from north_deg; add it when the geometry is mirrored)")
                progress(f"{n} left out at {zone[0]:g}-{zone[1]:g}: data on {w[n]['cover']:.0%} of the zone, white light "
                         f"{'not compared' if w[n]['agreement'] is None else format(w[n]['agreement'], '.2f')}{turn}")
        if names:
            hydrogen[zone] = h = np.any([hydrogen_mask(lights[n]) for n in names], 0)
            maps[zone] = {n: colour_map(lights[n], hydrogen=h, zone=zone) for n in names}

    # --- the tests
    results, arrays, columns, total_of = [], {}, {}, {}
    fakes = {}
    for zone in zones:
        if zone not in maps:
            continue
        total_of[zone] = combine(maps[zone].values())
        sats = {t["line"]: satellite_map(t["light"]["images"], total_of[zone]) for t in tests
                if t["zone"] == zone and "images" in t["light"]}
        if draws:
            progress(f"{zone[0]:g}-{zone[1]:g}: {draws} false colours made of brightness alone…")
            fakes[zone] = false_colours({n: lights[n] for n in maps[zone]}, maps[zone], hydrogen=hydrogen[zone],
                                        satellites=sats, draws=draws)
    for t in tests:
        zone, line = t["zone"], t["line"]
        rec = dict(line=line, means=_LINES[line], zone_rsun=list(zone), satellite=t["name"], cameras=enter[zone])
        if zone not in maps:
            rec.update(verdict="NOT JUDGED", missing=["no camera passes the white-light gate here: check centre, solar "
                                                      "north, mirror state and coverage"])
            results.append(rec)
            continue
        total, each = total_of[zone], list(maps[zone].values())
        sat = satellite_map(t["light"]["images"], total) if "images" in t["light"] else None
        oth = satellite_map(t["light"]["other"], total) if "other" in t["light"] else None
        rec["against_satellite"] = None if sat is None else compare(total, sat, line)
        rec["against_another_eclipse"] = None if oth is None else compare(total, oth, line)
        halves = [combine(each[k::2]) if len(each[k::2]) > 1 else each[k] for k in (0, 1)] if len(each) > 1 else None
        rec["cameras_against_cameras"] = None if halves is None else compare(halves[0], halves[1], line)
        rec["halves_against_satellite"] = None if halves is None or sat is None else [
            compare(h, satellite_map(t["light"]["images"], h), line) for h in halves]
        alone = None
        if line == "cold" and sat is not None:
            red = combine([red_alone(lights[n], hydrogen=hydrogen[zone], zone=zone) for n in enter[zone]])
            alone = rec["red_without_the_green"] = compare(red, satellite_map(t["light"]["images"], red), "cold")
        f = fakes.get(zone)
        rec["false_colours"] = None if f is None else f[line]
        false = None if f is None else f[line]["satellite" if sat is not None else "halves"]
        rec["percent_of_the_light"] = None if sat is None else {n: strength(m, satellite_map(t["light"]["images"], m), line)
                                                                for n, m in maps[zone].items()}
        rec["verdict"], rec["missing"] = judge(satellite=rec["against_satellite"], other=rec["against_another_eclipse"],
                                               cameras=rec["cameras_against_cameras"], false=false,
                                               halves=rec["halves_against_satellite"], alone=alone)
        if f is not None and halves is not None and sat is not None and \
                rec["cameras_against_cameras"]["correlation"] <= FALSE_FACTOR * f[line]["halves"]:
            rec["note"] = (f"brightness alone can make these cameras agree with one another up to {f[line]['halves']:.2f}: "
                           "here the evidence is the satellite, not their agreement")
        results.append(rec)
        arrays[f"{line}_{zone[0]:.2f}_{zone[1]:.2f}"] = getattr(total, line).astype(np.float32)
        sigma = lambda q: "—" if q is None else f"{q['sigma']:.1f}"
        progress(f"{line} {zone[0]:g}-{zone[1]:g}: {rec['verdict']} (satellite {sigma(rec['against_satellite'])} sigma, "
                 f"another eclipse {sigma(rec['against_another_eclipse'])}, cameras {sigma(rec['cameras_against_cameras'])})"
                 + "".join(f"\n    - {w}" for w in rec["missing"]))
        with _quiet():
            g = _band(np.log(lights[enter[zone][0]][1]), 1, 24)[:, _zone(zone)]
            col = columns.setdefault(line, dict(light=[], satellite=[], name=[]))
            col["light"].append((zone, g / (1.4826 * np.nanmedian(np.abs(g), 0))))
            if sat is not None:
                m = combine([colour_map(lights[n], hydrogen=hydrogen[zone], zone=zone, band=VIEW_BAND) for n in enter[zone]])
                s = satellite_map(t["light"]["images"], m)
                col["satellite"].append((zone, _smooth_view(_without(np.where(m.ok, s, np.nan), m.basis, m.ok))))
                col["name"] += [t["name"]] if t["name"] not in col["name"] else []      # from the Sun outwards

    # --- everything is ready: write
    out.mkdir(parents=True)
    files = {}
    views = {}
    for line, col in columns.items():
        zs = [z for z, _ in col["light"]]
        views[line] = {z: view([colour_map(lights[n], hydrogen=hydrogen[z], zone=z, band=VIEW_BAND) for n in enter[z]], line)
                       for z in zs}
        whole = _on_grid([(z, views[line][z][0][:, _zone(z)]) for z in zs])
        tint = {"hot": (1.0, .6, .2), "cold": (.45, .8, 1.0)}[line]
        n = max(len(enter[z]) for z in zs)
        cols = [("brightness, filtered", _on_grid(col["light"]), (1, 1, 1)),
                (f"colour of {n} camera{'s' if n > 1 else ''}", whole, tint)]
        if col["satellite"]:
            cols.append((" / ".join(col["name"]), _on_grid(col["satellite"]), tint))
        files[f"sheet {line}"] = str(aio.save_png(out / f"sheet_{line}.png", sheet(cols), description=(
            f"{line} corona ({_LINES[line]}); solar north up, east left; brighter = more than the brightness explains")))
    if picture:
        im, painted = picture["image"], []
        for line in picture["lines"]:
            zs = [tuple(r["zone_rsun"]) for r in results if r["line"] == line and r["verdict"] in ("PASS", "CANDIDATE")]
            if zs:
                t, b = [_on_grid([(z, views[line][z][k][:, _zone(z)]) for z in zs]) for k in (0, 1)]
                im = paint(im, picture["frame"], t, b, colour=COLOURS[line])
                painted += [dict(line=line, zone_rsun=list(z)) for z in zs]
        if painted:
            from PIL import Image
            j = Image.fromarray((im * 255 + .5).astype(np.uint8))
            exif = j.getexif()
            exif[0x010E] = "Overlay of the colour maps of ael on a finished picture; see colour.json. " + CREDIT.replace("—", "-")
            exif[0x0131] = f"ael {__version__}"
            kw = dict(icc_profile=picture["icc"]) if picture["icc"] else {}
            j.save(out / "painted.jpg", quality=93, subsampling=0, exif=exif, **kw)
            files["painted"] = str(out / "painted.jpg")
        else:
            progress("nothing to paint: no zone passed or is a candidate")
    np.savez_compressed(out / "maps.npz", radii_rsun=RADII, pa_deg=PA, **arrays)
    files["maps"] = str(out / "maps.npz")
    if share:
        (out / "measurements").mkdir()
        for c in cfg["cameras"]:
            if "image" in c:
                n = str(c["name"])
                f = save_measurement(out / "measurements" / f"{n}.npz", lights[n],
                                     {k: v for k, v in about[n].items() if not k.startswith("_")})
                files[f"measurement {n}"] = str(f)
    channels = {}
    for n in lights:
        z = next((z for z in zones if n in enter[z]), None)
        if z is None:
            continue
        c = maps[z][n].channels_rsun
        M = about[n].get("_axes")
        px = None if M is None else {q: [-(c[q][0] * M[i][0] + c[q][1] * M[i][1]) for i in (0, 1)] for q in "RB"}
        channels[n] = dict(coefficients_rsun=c, displacement_px=px)
    limits = ("The maps say where the light is greener or redder than its brightness explains, not a temperature in kelvin, "
              "and a camera cannot identify a spectral line. The two maps are not independent: each has a part of the other "
              "colour taken out. sigma is the correlation over the spread of the same test at "
              "every wrong rotation and mirror. Two halves of the cameras can also agree through what both take from the "
              "brightness: look at false_colours. A map painted on a picture is an overlay, not light of that picture.")
    rec = dict(product="hot and cool iron in the colour of the corona", library=f"ael {__version__}", credit=CREDIT,
               results=results, white_light=[dict(zone_rsun=list(z), cameras=white[z]) for z in zones],
               channels=channels, about={n: {k: v for k, v in a.items() if not k.startswith("_")} for n, a in about.items()},
               painted=painted if picture else None, false_draws=draws,
               thresholds=dict(cover=MIN_COVER, white_light=MIN_WHITE, sigma=PASS_SIGMA, another_eclipse=OTHER_SIGMA,
                               peak_deg=PEAK_DEG, half_of_the_cameras=HALF_SIGMA, false_factor=FALSE_FACTOR), files=files, limits=limits)
    (out / "colour.json").write_text(json.dumps(_json_safe(rec), indent=1, ensure_ascii=False), encoding="utf-8")
    aio.write_receipt(out / "receipt.json", product="colour maps of the corona", inputs=inputs, outputs=files,
                      parameters=_json_safe(cfg), gates=_json_safe({f"{r['line']} {r['zone_rsun']}": r["verdict"]
                                                                    for r in results}), notes=limits)
    return _json_safe(dict(results=[dict(line=r["line"], zone=r["zone_rsun"], verdict=r["verdict"], missing=r["missing"])
                                    for r in results], out=str(out / "colour.json")))
