"""Linear CFA/RGB stacking with explicit, frozen calibration and registration.

All affine matrices map reference pixel centres to input pixel centres. CFA samples
are interpolated once, directly onto the declared canvas. No demosaicing, auto crop,
cloud fitting, registration guess or saturation reconstruction is hidden here.
"""
from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path

import cv2
import numpy as np

from . import calibrate, io, seams
from .filters import normalized_gaussian
from .geometry import EclipseGeometry


def smoothstep(x, lo, hi):
    if not hi > lo:
        raise ValueError("smoothstep requires hi > lo")
    q = np.clip((x - lo) / (hi - lo), 0, 1)
    return q * q * (3 - 2 * q)


def entry_shares(weight, level):
    """The share of every frame of a pixel when each level of entry is split among the frames that have reached it.

    ``weight`` and ``level``: ``(frames, pixels)``. The weight is what the frame would weigh once it is fully in
    (exposure, saturation); the level says how far in it is, from 0 (not yet) to 1 (as far in as the frame that is
    farthest in). Every slice of level goes to the frames whose level is at least that, in proportion to their
    weights::

        share_j = w_j * sum over m >= j of (L_m - L_m+1) / (w_1 + ... + w_m)      frames sorted by falling level

    With every level at 1 this is ``w_j / sum(w)``, the weights that give the least noise. A frame that comes in where
    others are settled gets its level times the share it would have, however much heavier it is than they are: a
    ramp of the *weight* cannot do that, because a frame a hundred times heavier takes the pixel over in the first
    hundredth of its ramp. Frames with equal levels can be sorted either way: the result is the same.

    Returns float64 ``(frames, pixels)``. A column adds up to the highest level of the pixel among the frames that
    have weight (1 when the levels were divided by it), and to 0 where no frame has weight."""
    w = np.where(np.isfinite(weight) & (weight > 0), weight, 0).astype(np.float64)
    lev = np.where(w > 0, np.clip(np.nan_to_num(level), 0, 1), 0).astype(np.float64)
    order = np.argsort(-lev, axis=0, kind='stable')
    ws = np.take_along_axis(w, order, 0)
    ls = np.take_along_axis(lev, order, 0)
    cum = np.cumsum(ws, 0)
    step = ls - np.vstack([ls[1:], np.zeros((1, ls.shape[1]))])
    per_weight = np.where(cum > 0, step / np.maximum(cum, 1e-300), 0)
    part = ws * np.cumsum(per_weight[::-1], 0)[::-1]
    out = np.empty_like(part)
    np.put_along_axis(out, order, part, 0)
    return out


MOON_RADIUS_SPREAD_PX = 1.0   # frames whose Moon radii differ by more than this are told: the Moon has one size
ENTRY_TIE_PX = 0.75        # entry "share": a frame this close behind the one farthest in counts as coming in with it
ENTRY_MEMORY_GIB = 6.0     # what "entry: share" may keep of the pixels where some frame is coming in
MISMATCH_CELL_PX = 16      # the frames are compared with the stack in cells this wide
MISMATCH_MIN_DN = 100.0    # a cell of a frame counts from this mean signal, in DN above black
MISMATCH_RING = (1.15, 2.5)   # where, in solar radii from the Sun's centre
MATCH_SIGMA_CELLS = 3.0    # match_frames: the ratio of a frame to the stack is smoothed over this many cells
MATCH_SCALE_MIN_DN = 15.0  # match_frames: a frame too faint for a field gets one scale from the cells that hold this


def frame_fields(cells, stack_cells, exposures):
    """What brings each frame to the stack of all of them, at large scale (``stack.match_frames``).

    Arguments as in :func:`frame_mismatch`. For every frame, its ratio to the stack in the cells where it is fully in
    and holds ``MISMATCH_MIN_DN`` or more, smoothed with a Gaussian of ``MATCH_SIGMA_CELLS`` cells over those cells
    only; away from them it tends to the median of the ratio. A frame with fewer than 50 such cells (the bursts of
    the contacts, which only hold light beside the limb) gets one scale instead, the median of its ratio where it
    holds ``MATCH_SCALE_MIN_DN`` or more: at that level an error of its black level counts for a percent or two,
    and the row says "one scale". With fewer than 50 of those too it is left as it is.

    Returns ``(fields, rows)``: float32 ``(frames, h, w)`` to divide each frame by, and what was done to each one.
    Nothing is added to a frame and no value is moved from one place to another: each frame is multiplied by a smooth
    factor so that, where they overlap, all agree with their own mean. What they disagreed about (the transparency
    of the sky from one frame to the next, an exposure time, the brightness of the sky) no longer makes a step where
    the stack changes its frames. It is a match of levels, not a physical correction: far from the Sun the frames
    differ by their sky, which adds and does not multiply, so a matched stack is not for measuring the sky."""
    cells = np.asarray(cells, np.float64)
    ref = np.broadcast_to(np.asarray(stack_cells, np.float64), cells.shape)
    e = np.asarray(exposures, np.float64)
    fields = np.ones(cells.shape, np.float32)
    rows = []
    with np.errstate(invalid='ignore', divide='ignore'):
        ratio = cells/ref
    for k in range(len(cells)):
        ok = np.isfinite(ratio[k]) & (ref[k] > 0) & (ratio[k] > .5) & (ratio[k] < 2) & (cells[k]*e[k] >= MISMATCH_MIN_DN)
        n = int(ok.sum())
        if n < 50:
            faint = np.isfinite(ratio[k]) & (ref[k] > 0) & (ratio[k] > .5) & (ratio[k] < 2) & (cells[k]*e[k] >= MATCH_SCALE_MIN_DN)
            m = int(faint.sum())
            if m < 50:
                rows.append(dict(matched='no: too little light where it overlaps the others', cells=m))
                continue
            scale = float(np.median(ratio[k][faint]))
            fields[k] = np.clip(scale, .5, 2)
            rows.append(dict(matched='one scale', cells=m, median=round(scale, 5), lowest=round(scale, 5), highest=round(scale, 5)))
            continue
        scale = float(np.median(ratio[k][ok]))
        top = cv2.GaussianBlur(np.where(ok, ratio[k], 0).astype(np.float32), (0, 0), MATCH_SIGMA_CELLS)
        under = cv2.GaussianBlur(ok.astype(np.float32), (0, 0), MATCH_SIGMA_CELLS)
        fields[k] = np.clip((top+.05*scale)/(under+.05), .5, 2)
        rows.append(dict(matched='yes', cells=n, median=round(scale, 5), lowest=round(float(fields[k][ok].min()), 5),
                         highest=round(float(fields[k][ok].max()), 5)))
    return fields, rows


def frame_mismatch(cells, stack_cells, exposures, zone, names=None):
    """How much the frames of a stack disagree about the same place, measured on them (after flux_scale).

    ``cells``: ``(frames, h, w)``, the mean luminance of each frame in coarse cells (DN per second, NaN where the frame
    was not fully in: beside its limb, near its ceiling, outside its sensor). ``stack_cells``: the stack mean over precisely those pixels per frame, or a shared 2D reference.
    ``zone``: the cells that count (inner corona). A frame is measured where its cell holds ``MISMATCH_MIN_DN`` or more.

    ``measured``: per cell seen by four frames or more, the gap between the 5th and the 95th percentile of their ratios
    to the stack; then the median over those cells. It is what :func:`ael.seams.judge` calls the mismatch: the most
    two frames disagree. ``per_frame`` has each frame's ``scale``, the median of its ratio to the stack: multiply its
    flux_scale by it and the frames agree better. ``None`` when nothing could be measured."""
    cells = np.asarray(cells, np.float64)
    ref = np.broadcast_to(np.asarray(stack_cells, np.float64), cells.shape)
    e = np.asarray(exposures, np.float64)[:, None, None]
    with np.errstate(invalid='ignore', divide='ignore'):
        ratio = np.where(zone[None] & np.isfinite(cells) & (cells*e >= MISMATCH_MIN_DN) & np.isfinite(ref) & (ref > 0),
                         cells/ref, np.nan)
    per_frame = []
    for k in range(len(ratio)):
        n = int(np.isfinite(ratio[k]).sum())
        row = dict(scale=round(float(np.nanmedian(ratio[k])), 5) if n >= 20 else None, cells=n)
        if names is not None:
            row = dict(frame=names[k], **row)
        per_frame.append(row)
    seen = np.isfinite(ratio).sum(0)
    several = seen >= 4
    if int(several.sum()) < 20:
        return dict(measured=None, cells=int(several.sum()), frames_measured=sum(r['scale'] is not None for r in per_frame),
                    per_frame=per_frame)
    lo, hi = np.nanpercentile(ratio[:, several], [5, 95], axis=0)
    scales = [r['scale'] for r in per_frame if r['scale'] is not None]
    return dict(measured=round(float(np.median(hi-lo)), 5), cells=int(several.sum()),
                frames_measured=len(scales), scales_range=[min(scales), max(scales)] if scales else None,
                per_frame=per_frame)


def entry_ramp(limb_distance, xx, yy, native_shape, guard, fade):
    """How far in a frame is at each pixel, from 0 to 1 (``stack.entry: "share"``).

    The product of one ramp ``fade`` px long per border of the frame's own: its limb plus the guard, and the four
    edges of its sensor (``xx``, ``yy``: the pixel in the frame's native coordinates). A product and not the nearest
    border: where two borders meet, at a corner, it has no crease. At an edge of the sensor the ramp starts half a
    pixel outside the centre of the last pixel, which is where the frame's support reaches one half: it starts from
    zero, without a step, and the picture loses no row or column."""
    hn, wn = native_shape
    r = smoothstep(limb_distance, guard, guard+fade)
    for inside in (xx, wn-1-xx, yy, hn-1-yy):
        r = r*smoothstep(inside+.5, 0, fade)
    return r


def edge_depths(xx, yy, native_shape):
    """How many pixels inside each edge of its sensor a frame is: ``(4, ...)``, left, right, top and bottom, counted
    from half a pixel outside the centre of the last pixel (where the support of the frame reaches one half)."""
    hn, wn = native_shape
    return np.stack([xx+.5, wn-.5-xx, yy+.5, hn-.5-yy])


def edge_levels(depths, farthest, fade, tie=None):
    """How far in a frame is from the edges of its sensor, for :func:`entry_levels` (``stack.entry: "share"``).

    ``depths``: this frame's :func:`edge_depths`. ``farthest``: at each pixel and for each of the four edges, the
    largest depth among all the frames (whether or not their sensor holds the pixel: a frame that ends on another
    side, at a corner, still leads on this one, so nothing changes hands there; the frames that are left share the
    corner by the ratio of their levels). For each edge the level is the frame's own ramp,
    ``fade`` px long from its own edge, whatever the other frames do; the frame that reaches farthest out on that side
    has level 1, and so does, in part, a frame within ``tie`` px of it (``ENTRY_TIE_PX``). The result is the product of
    the four.

    Why not the ratio of a frame's ramp to the ramp of the frame that reaches farthest: near the border of the picture
    both ramps are small and their ratio grows within the lag between the two frames, not within the ramp. Frames that
    drifted end a few pixels apart; where a burst of short exposures reaches farthest and a long one ends two pixels
    behind, the long one took a quarter of the pixel in its first pixel and the stack kept a fold all along the
    border. With frames that only differ by a translation the order of the frames on each side is the same along the
    whole edge, so nothing changes hands along it."""
    tie = ENTRY_TIE_PX if tie is None else float(tie)
    level = 1.0
    for own, far in zip(depths, farthest):
        ramp = smoothstep(own, 0, fade)
        with np.errstate(invalid='ignore'):
            behind = np.where(np.isfinite(far), far-own, 0)
        level = level*(ramp+(1-ramp)*(1-smoothstep(behind, 0, tie)))
    return level


def entry_levels(ramp, edge, weight, exposure):
    """The level of entry of each frame at each pixel, for :func:`entry_shares` (``stack.entry: "share"``).

    ``ramp``: the frame's ramp from its own limb plus the guard; ``edge``: its :func:`edge_levels`; ``weight``: what
    it would weigh; all ``(frames, pixels)``. ``exposure``: ``(frames, 1)``. The level is the product of the two,
    divided by the highest among the frames that still have weight. Beside the limb that is the frame farthest in:
    the frames follow the Moon, each comes in a little after the one before, and its level is its ramp as a fraction
    of the ramp of the frame farthest in. While that frame burns out it gives the place up little by little (its
    level counts for as much of its weight as it still has): no frame holds a pixel with no weight."""
    has = weight > 0
    level = np.where(has, ramp*edge, 0)
    top = (level*np.minimum(weight/exposure, 1)).max(0)
    return np.where(has & (top > 0), np.minimum(level/np.maximum(top, 1e-300), 1), 0)


def full_resolution_affine(matrix):
    """Half-resolution superpixel registration -> full-resolution pixel centres.

    A half-resolution sample is centred at (2*x + .5, 2*y + .5).
    Apply the returned matrix directly to (x,y); never subtract .5 again.
    """
    m = affine(matrix).copy()
    m[:, 2] = 2 * m[:, 2] + .5 - m[:, :2] @ np.array([.5, .5])
    return m


def affine(value):
    m = np.asarray(value, np.float64)
    if m.shape != (2, 3) or not np.isfinite(m).all() or abs(np.linalg.det(m[:, :2])) < 1e-8:
        raise ValueError("reference_to_input must be a finite, invertible 2x3 affine")
    return m


def union_canvas(shapes, matrices):
    """Full union of sensor footprints, with no extra half-pixel in the mapping."""
    points = []
    for (h, w), matrix in zip(shapes, matrices):
        m = affine(matrix)
        corners = np.array([[-.5, -.5], [w-.5, -.5], [-.5, h-.5], [w-.5, h-.5]])
        points.append((corners - m[:, 2]) @ np.linalg.inv(m[:, :2]).T)
    p = np.concatenate(points)
    origin = np.floor(p.min(axis=0) + .5).astype(int)
    end = np.ceil(p.max(axis=0) + .5).astype(int)
    return (int(end[1]-origin[1]), int(end[0]-origin[0])), tuple(map(int, origin))


def hot_pixel_mask(planes, *, threshold=6.0, persistence=.8, read_noise_dn=3.0,
                   gain_e_per_dn=1.0):
    """Persistent signed outliers, normalised by LOCAL shot/read/texture noise.

    Input: same CFA plane in >=3 dithered exposures. Never use on a stationary
    scene: unresolved stars would be indistinguishable from fixed sensor defects.
    Pixels are rejected, not replaced. NaN/saturated samples do not vote.
    """
    if len(planes) < 3 or threshold <= 0 or not .5 < persistence <= 1:
        raise ValueError("hot pixels require >=3 frames, threshold >0 and persistence in (.5,1]")
    if not np.isfinite([read_noise_dn, gain_e_per_dn]).all() or read_noise_dn < 0 or gain_e_per_dn <= 0:
        raise ValueError('read_noise_dn >=0 and gain_e_per_dn >0 required')
    pos = np.zeros(planes[0].shape, np.uint16)
    neg = np.zeros_like(pos); count = np.zeros_like(pos)
    for p in planes:
        p = np.asarray(p, np.float32)
        ok = np.isfinite(p)
        a = np.where(ok, p, 0)
        med = cv2.medianBlur(a, 3)
        residual = a - med
        local = 1.4826 * cv2.medianBlur(np.abs(residual), 5)
        sigma = np.maximum(local, np.sqrt(np.maximum(med, 0) / gain_e_per_dn + read_noise_dn**2))
        good = ok & (cv2.boxFilter(ok.astype(np.float32), -1, (5, 5),
                                 borderType=cv2.BORDER_CONSTANT) > .999)
        z = residual / np.maximum(sigma, 1e-6)
        pos += good & (z > threshold); neg += good & (z < -threshold); count += good
    return (count >= 3) & (np.maximum(pos, neg) >= persistence * count)


def _path(base, value):
    p = Path(value).expanduser()
    return p if p.is_absolute() else base / p


def _coarse(a, shape):
    """A smooth field given on a coarser grid, ceil(H/q) x ceil(W/q) cells for an integer step q (cell i centred on
    native pixel q*i + (q-1)/2), brought to the native grid by bilinear interpolation. Anything else is returned as
    it is, for the broadcasting check."""
    a = np.asarray(a)
    if a.ndim != 2 or len(shape) != 2 or a.shape == tuple(shape):
        return a
    for q in range(2, 129):
        if a.shape == (-(-shape[0] // q), -(-shape[1] // q)):
            big = cv2.resize(np.ascontiguousarray(a, np.float32), (a.shape[1] * q, a.shape[0] * q),
                             interpolation=cv2.INTER_LINEAR)
            return big[:shape[0], :shape[1]]
    return a


def _field(value, base, shape, name, *, positive=False, missing=False):
    """A scalar or a native-shape calibration field (a smooth one may come on a coarser grid: :func:`_coarse`). With
    ``missing``, NaN marks a pixel the field has no value for: the frame is then left without data there (a flat that
    saw no light at a pixel cannot correct it)."""
    a = io.load_array(_path(base, value)) if isinstance(value, str) else np.asarray(value, np.float32)
    a = _coarse(a, shape)
    try:
        a = np.broadcast_to(a, shape)
    except ValueError as e:
        raise ValueError(f"{name}: expected scalar or native input shape {shape}") from e
    known = np.isfinite(a)
    if (not missing and not known.all()) or np.isinf(a).any() or (positive and (a[known] <= 0).any()):
        raise ValueError(f"{name} must be finite" + (" and positive" if positive else "")
                         + (" where it has a value (NaN: no value)" if missing else ""))
    return a


def _read(frame, base):
    p = _path(base, frame['path'])
    kind = frame.get('kind', 'raw')
    if kind == 'raw':
        raw = calibrate.read_raw(p, full=False)
        return raw['bayer'].astype(np.float32), raw['pattern']
    a = np.asarray(io.load_array(p), np.float32)
    if kind == 'bayer':
        pat = np.asarray(frame['pattern'])
        if a.ndim != 2 or pat.shape != (2, 2) or sorted(pat.ravel()) != ['B', 'G', 'G', 'R']:
            raise ValueError("bayer input needs a 2D mosaic and an RGB Bayer pattern")
        return a, pat
    if kind == 'rgb' and a.ndim == 3 and a.shape[-1] == 3:
        return a, None
    raise ValueError("kind must be raw, bayer, or rgb (linear sensor DN, HxWx3)")


def _prepare(frame, base):
    raw, pat = _read(frame, base)
    shape = raw.shape
    black = _field(frame['black'], base, shape, 'black')
    white = _field(frame['white'], base, shape, 'white')
    if np.any(white <= black):
        raise ValueError('white must exceed black')
    dark = _field(frame.get('dark', frame['black']), base, shape, 'dark')
    # A flat pixel without a value (NaN) makes the value NaN, and resample_frame leaves it out like a saturated one.
    flat = _field(frame.get('flat', 1), base, shape, 'flat', positive=True, missing=True)
    transmission = _field(frame.get('transmission', 1), base, shape, 'transmission', positive=True)
    background = _field(frame.get('background', 0), base, shape, 'background')
    exposure = float(frame['exposure_s'])
    scale = float(frame.get('flux_scale', 1))
    if not np.isfinite(exposure * scale) or exposure <= 0 or scale <= 0:
        raise ValueError('exposure_s and flux_scale must be finite and positive')
    # Background is a native DN/s field after dark/flat; transmission is dimensionless.
    value = ((raw - dark) / flat / exposure - background) / (scale * transmission)
    frac = float(frame.get('linearity_fraction', .95))
    if not 0 < frac <= 1:
        raise ValueError('linearity_fraction must be in (0,1]')
    ratio = (raw - black) / (frac * (white - black))
    return value.astype(np.float32), ratio.astype(np.float32), pat


def _remap(a, x, y):
    return cv2.remap(np.ascontiguousarray(a, np.float32), x, y, cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def _sensor_support(x, y, shape, bayer):
    """Match the geometric half-support test in resample_frame, including fractional corners.

    Only the outer strip needs interpolation. Sample each CFA plane at its own offset and pitch.
    Use the same OpenCV interpolation table for both the test and the image.
    """
    h, w = shape
    step = 2 if bayer else 1
    inside = (x >= step-1) & (x <= w-step) & (y >= step-1) & (y <= h-step)
    edge = (~inside) & (x >= -1) & (x <= w) & (y >= -1) & (y <= h)
    if edge.any():
        xx, yy = x[edge], y[edge]
        ok = np.ones(xx.size, bool)
        # cv2.remap accepts fewer than 32767 points along either axis.
        for oy in range(step):
            for ox in range(step):
                ones = np.ones(((h+step-1-oy)//step, (w+step-1-ox)//step), np.float32)
                for start in range(0, xx.size, 30000):
                    sl = slice(start, start+30000)
                    u = ((xx[sl]-ox)/step).astype(np.float32)
                    v = ((yy[sl]-oy)/step).astype(np.float32)
                    ok[sl] &= _remap(ones, u[None], v[None])[0] >= .5
        inside[edge] = ok
    return inside


def _cell_means(values, mask, size):
    share = cv2.resize(mask.astype(np.float32), size, interpolation=cv2.INTER_AREA)
    total = cv2.resize(np.where(mask, values, 0).astype(np.float32), size, interpolation=cv2.INTER_AREA)
    return np.where(share >= .5, total/np.maximum(share, 1e-6), np.nan)


def resample_frame(value, ratio, pattern, x, y, *, hot=None, taper_start=.8):
    """One interpolation of observed CFA planes (or RGB), one taper for ALL colours.

    Geometric support is independent of the saturation taper. Saturation and hot
    pixels are excluded before interpolation; the taper never enters its numerator.
    """
    return _resample_frame(value, ratio, pattern, x, y, hot, taper_start, None)[:4]


def _resample_frame(value, ratio, pattern, x, y, hot, taper_start, common):
    """Also return the valid fraction of available samples at shared sensor edges.

    Keep absolute support for admission and for the support map. Only the final
    shared-field weights need a separate fraction. Store it on the perimeter to
    avoid allocating additional full-size colour planes for large RAW files.
    """
    if common is not None:
        h, w = value.shape[:2]
        step = 1 if pattern is None else 2
        edge = np.flatnonzero(common & ((x < step-1) | (x > w-step) | (y < step-1) | (y > h-step)))
        fractions = np.zeros((3, edge.size), np.float32)
    if pattern is None:
        planes = [(k, value[..., k], ratio[..., k], 0, 0, 1) for k in range(3)]
    else:
        planes = [('RGB'.index(pattern[oy, ox]), value[oy::2, ox::2], ratio[oy::2, ox::2], ox, oy, 2)
                  for oy in range(2) for ox in range(2)]
    nums = [np.zeros_like(x) for _ in range(3)]
    dens = [np.zeros_like(x) for _ in range(3)]
    counts = [0, 0, 0]
    maximum = np.zeros_like(x)
    geometric = np.ones_like(x)
    for i, (c, a, r, ox, oy, step) in enumerate(planes):
        xx = ((x-ox)/step).astype(np.float32); yy = ((y-oy)/step).astype(np.float32)
        finite = np.isfinite(a) & np.isfinite(r)
        good = finite & (r < 1)
        if hot is not None:
            good &= ~hot[i]
        nums[c] += _remap(np.where(good, a, 0), xx, yy)
        den = _remap(good, xx, yy)
        dens[c] += den; counts[c] += 1
        footprint = _remap(np.ones_like(a), xx, yy)
        geometric = np.minimum(geometric, footprint)
        if common is not None:
            # The denominator includes defective and saturated neighbours inside
            # the sensor. Normalise each phase before averaging the two greens.
            available = footprint.flat[edge]
            fractions[c] += np.divide(den.flat[edge], available, out=np.zeros_like(available),
                                      where=available > 0)
        ratio_good = finite if hot is None else finite & ~hot[i]
        ratio_support = _remap(ratio_good, xx, yy)
        rr = _remap(np.where(ratio_good, np.maximum(r, 0), 0), xx, yy) / np.maximum(ratio_support, 1e-12)
        maximum = np.maximum(maximum, rr)
    support = np.minimum.reduce([d/n for d, n in zip(dens, counts)])
    result = np.stack([n/np.maximum(d, 1e-12) for n, d in zip(nums, dens)], axis=-1)
    taper = 1 - smoothstep(maximum, taper_start, 1)
    relative = None
    if common is not None:
        fractions /= np.asarray(counts, np.float32)[:, None]
        relative = (edge, fractions.min(axis=0))
    return result, support, geometric, taper, relative


# The base instant. During the totality the Moon crosses the Sun, so a picture shows the Moon of ONE instant: its disc,
# and the prominences and beads beside it. The corona comes from every frame, each one outside its own Moon. Beside the
# base Moon, on the side it is moving towards, only the frames taken before the Moon got there show the corona; when the
# base is the first instant (or the last) there are none, and a band is left that no frame shows clear of its own limb.
BASE_CHOICES = {'first': 0.0, 'middle': 0.5, 'last': 1.0}


def moon_track(frames, matrices):
    """Every frame's Moon on the reference canvas: centres (n,2) and radii (n,). ``reference_to_input`` takes reference
    pixel centres to input ones, so a Moon measured on a frame goes back through its inverse."""
    centres, radii = [], []
    for f, m in zip(frames, matrices):
        a = np.vstack([np.asarray(m, np.float64), [0, 0, 1]])
        centres.append(np.linalg.solve(a, [float(f['moon_xy'][0]), float(f['moon_xy'][1]), 1.0])[:2])
        radii.append(float(f['moon_radius_px']) / np.sqrt(abs(np.linalg.det(a[:2, :2]))))
    return np.array(centres), np.array(radii)


def _track(frames, centres):
    """The two farthest Moons of the frames, the earlier first (capture ``time_s`` when every frame has it, else the
    order of the recipe), the length between them and every frame's place along that line (0 first, 1 last)."""
    order = [float(f['time_s']) for f in frames] if all('time_s' in f for f in frames) else list(range(len(frames)))
    gaps = np.hypot(centres[:, None, 0] - centres[None, :, 0], centres[:, None, 1] - centres[None, :, 1])
    i, j = (int(v) for v in np.unravel_index(int(np.argmax(gaps)), gaps.shape))
    if order[i] > order[j]:
        i, j = j, i
    a, b, length = centres[i], centres[j], float(gaps[i, j])
    place = (centres - a) @ (b - a) / length ** 2 if length > 0 else np.zeros(len(centres))
    return a, b, length, place


def moon_radius_report(radii):
    """Whether the frames give the Moon one size (the radii of :func:`moon_track`, in reference pixels).

    During a totality the Moon's disc keeps its size to a few parts in a hundred thousand. A frame that is given a
    smaller radius than the others (a long exposure, where the inner corona spills over the limb and the dark disc
    looks smaller) is taken to show corona where it shows its own Moon, and with its long exposure it takes those
    pixels over. ``warning`` is ``None`` when the radii agree within ``MOON_RADIUS_SPREAD_PX``."""
    r = np.asarray(radii, np.float64)
    lowest, highest = float(r.min()), float(r.max())
    one = bool(highest-lowest <= MOON_RADIUS_SPREAD_PX)
    warning = None if one else (
        f'the frames give the Moon radii from {lowest:.2f} to {highest:.2f} px. The Moon has one size during a totality: '
        'a smaller disc on a long exposure is the inner corona spilling over the limb, and that frame then puts its own '
        'Moon over the corona of the others. Use one reference radius. Set native moon_radius_px to that radius times the square root of the absolute '
        'linear determinant of reference_to_input (measure on the shortest '
        "exposures, where nothing burns), keep each frame's own moon_xy, and stack again before you read the seams "
        'verdicts.')
    return dict(lowest_px=round(lowest, 3), highest_px=round(highest, 3), spread_px=round(highest-lowest, 3),
                limit_px=MOON_RADIUS_SPREAD_PX, one_radius=one, warning=warning)


def resolve_base(setting, frames, centres, radii):
    """The Moon of the base instant on the reference canvas: ``dict(xy, radius_px, position, how)``.

    ``setting``: ``"first"``, ``"middle"`` or ``"last"`` (of the Moon's path over the frames), ``{"frame": name or
    index}``, ``{"position": p}`` (0 the first Moon, 1 the last; outside 0..1 the path is prolonged) or ``{"moon_xy":
    [x, y]}`` in reference pixels, with ``"moon_radius_px"`` if it is not the frames' median radius."""
    a, b, length, place = _track(frames, centres)
    radius = float(np.median(radii))
    names = [Path(str(f['path'])).name for f in frames]
    if isinstance(setting, str) and setting in BASE_CHOICES:
        p = BASE_CHOICES[setting]
        return dict(xy=(a + p * (b - a)).tolist(), radius_px=radius, position=p,
                    how=f'the {setting} of the Moon\'s path over the frames')
    if isinstance(setting, dict) and set(setting) == {'frame'}:
        k = setting['frame']
        if isinstance(k, str):
            if names.count(k) != 1:
                raise ValueError(f'base_instant frame {k!r} is not the name of exactly one frame')
            k = names.index(k)
        if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k < len(frames):
            raise ValueError('base_instant frame must be a file name or an index of the frames')
        return dict(xy=centres[k].tolist(), radius_px=float(radii[k]), position=float(place[k]),
                    how=f'the Moon of frame {names[k]}')
    if isinstance(setting, dict) and set(setting) == {'position'}:
        p = float(setting['position'])
        if not np.isfinite(p):
            raise ValueError('base_instant position must be finite')
        return dict(xy=(a + p * (b - a)).tolist(), radius_px=radius, position=p,
                    how=f'{p:.3g} of the way from the first Moon of the frames to the last')
    if isinstance(setting, dict) and 'moon_xy' in setting and set(setting) <= {'moon_xy', 'moon_radius_px'}:
        xy = np.asarray(setting['moon_xy'], np.float64)
        r = float(setting.get('moon_radius_px', radius))
        if xy.shape != (2,) or not np.isfinite(xy).all() or not np.isfinite(r) or r <= 0:
            raise ValueError('base_instant moon_xy needs two finite coordinates and a positive radius')
        return dict(xy=xy.tolist(), radius_px=r, position=float((xy - a) @ (b - a) / length ** 2) if length > 0 else 0.0,
                    how='a Moon declared in the recipe (reference pixels)')
    raise ValueError('base_instant must be "first", "middle", "last", {"frame": name or index}, {"position": p} or '
                     '{"moon_xy": [x, y]}')


def base_coverage(centres, radii, base, guard, *, sectors=36, maps=False):
    """Corona beside the base Moon that no frame shows clear of its own limb, from the geometry alone (every frame is
    taken to cover the surroundings of the Moon; the stack counts again on the data).

    ``empty_pixels``: outside the base Moon and within ``guard`` px of the limb in every frame. ``never_observed_pixels``:
    those that every frame has under its Moon, which nothing can fill. ``arcs_deg``: where, in degrees clockwise from the
    top of the image around the base Moon. With ``maps`` the boolean maps and the distance to the base limb come too,
    over ``box_xyxy`` (reference pixels, end excluded)."""
    (bx, by), br, m = base['xy'], float(base['radius_px']), float(guard) + 8
    x0 = int(np.floor(min(float((centres[:, 0] - radii).min()), bx - br) - m))
    x1 = int(np.ceil(max(float((centres[:, 0] + radii).max()), bx + br) + m)) + 1
    y0 = int(np.floor(min(float((centres[:, 1] - radii).min()), by - br) - m))
    y1 = int(np.ceil(max(float((centres[:, 1] + radii).max()), by + br) + m)) + 1
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dmax = np.full(yy.shape, -np.inf, np.float32)
    for (mx, my), r in zip(centres, radii):
        np.maximum(dmax, np.hypot(xx - np.float32(mx), yy - np.float32(my)) - np.float32(r), out=dmax)
    dbase = np.hypot(xx - np.float32(bx), yy - np.float32(by)) - np.float32(br)
    empty = (dbase > 0) & (dmax <= guard)
    never = (dbase > 0) & (dmax <= 0)
    angle = np.degrees(np.arctan2(xx - np.float32(bx), -(yy - np.float32(by)))) % 360
    hit = np.bincount((angle[empty] / (360 / sectors)).astype(int) % sectors, minlength=sectors) > 0
    arcs = []
    if hit.all():
        arcs = [[0.0, 360.0]]
    elif hit.any():
        start = next(k for k in range(sectors) if hit[k] and not hit[k - 1])
        k = 0
        while k < sectors:
            if hit[(start + k) % sectors]:
                n = 1
                while hit[(start + k + n) % sectors]:
                    n += 1
                arcs.append([(start + k) % sectors * 360.0 / sectors, (start + k + n) % sectors * 360.0 / sectors])
                k += n
            else:
                k += 1
    out = dict(empty_pixels=int(empty.sum()), never_observed_pixels=int(never.sum()),
               max_width_px=round(float(dbase[empty].max()), 2) if empty.any() else 0.0, arcs_deg=arcs,
               box_xyxy=[x0, y0, x1, y1])
    if maps:
        out.update(empty=empty, never=never, distance_to_base_limb=dbase)
    return out


def coverage_table(frames, centres, radii, guard, steps=11):
    """What every base instant along the Moon's path would leave without clean data, and the best one (the fewest
    empty pixels; among equals, the nearest to the middle)."""
    rows = []
    for p in np.linspace(0, 1, steps):
        c = base_coverage(centres, radii, resolve_base({'position': float(p)}, frames, centres, radii), guard)
        rows.append(dict(position=round(float(p), 3), empty_pixels=c['empty_pixels'],
                         never_observed_pixels=c['never_observed_pixels'], max_width_px=c['max_width_px']))
    best = min(rows, key=lambda r: (r['empty_pixels'], abs(r['position'] - .5)))
    return rows, best


def _name(position):
    return {0.0: '"first"', 0.5: '"middle"', 1.0: '"last"'}.get(position, '{"position": %g}' % position)


def _ask_base(frames, centres, radii, guard):
    rows, best = coverage_table(frames, centres, radii, guard)
    length = _track(frames, centres)[2]
    show = [r for r in rows if r['position'] in (0.0, 0.5, 1.0)]
    return ('stack.base_instant is missing. ASK THE USER before stacking: which instant of the eclipse is the base of the '
            'picture? Its Moon, prominences and beads are the ones the picture shows; the corona comes from every frame. '
            'Then set stack.base_instant to "first", "middle" or "last" (of the Moon\'s path over the frames), '
            '{"frame": <file name>}, {"position": p} (0 the first Moon, 1 the last) or {"moon_xy": [x, y]} in reference '
            f'pixels. Over these frames the Moon moves {length:.1f} px; corona beside the limb left without clean data: ' +
            ', '.join(f"{_name(r['position'])} {r['empty_pixels']} px" for r in show) +
            f"; the fewest with {_name(best['position'])} ({best['empty_pixels']} px). "
            '`python -m ael coverage --config <recipe>` prints the whole table without stacking.')


def _ask_empty(frames, centres, radii, guard, base, found):
    best = coverage_table(frames, centres, radii, guard)[1]
    arcs = ', '.join(f'{a:.0f}-{b:.0f}' for a, b in found['arcs_deg'])
    never = found['never_observed_pixels']
    return (f"With {base['how']} as the base instant, {found['empty_pixels']} pixels of corona beside the Moon have no clean "
            f"data: a band up to {found['max_width_px']:.1f} px wide at {arcs} degrees clockwise from the top of the image. "
            f"No frame shows them farther than {guard:g} px from its own limb. TELL THE USER and let them choose: "
            + (f"(1) another base instant: {_name(best['position'])} leaves {best['empty_pixels']} px; "
               if best['empty_pixels'] < found['empty_pixels'] else
               '(1) no other base instant along the Moon\'s path leaves fewer; ') +
            '(2) keep this Moon and take there the corona of the frames that show those pixels beside their own limb, a '
            'few seconds away (stack.empty_pixels: "fill"): observed light, blurred by the limb, declared in the receipt' +
            (f'; {never} of them are under the Moon in every frame and stay without data' if never else '') +
            '; (3) keep this Moon and leave them without data (stack.empty_pixels: "keep").')


# The limb margin. A frame enters the stack from moon_guard_px of its own limb as it is: the light that its blurred limb
# takes from the corona beside it is not divided out. Where several frames have their limb at nearly the same place
# their losses add up into a groove, and a detail filter draws it as a line parallel to the limb. The guard should start
# where the limb takes less than this fraction of the light.
LIMB_LOSS_LIMIT = .005


def _loss_curve(spec):
    """``stack.limb_loss`` as the fraction of light that a frame's limb takes at a distance (px) outside it, the span
    of distances that was measured (None for a Gaussian) and how it was declared."""
    if not isinstance(spec, dict) or len(spec) != 1 or not set(spec) <= {'psf_sigma_px', 'measured'}:
        raise ValueError('limb_loss must be {"psf_sigma_px": sigma} or {"measured": [[distance_px, fraction lost], ...]}')
    if 'psf_sigma_px' in spec:
        s = float(spec['psf_sigma_px'])
        if not np.isfinite(s) or s <= 0:
            raise ValueError('limb_loss psf_sigma_px must be finite and positive')
        return (lambda d: .5 * math.erfc(d / (s * math.sqrt(2)))), None, (
            f'a Gaussian blur of sigma {s:g} px, a lower bound: a measured loss falls more slowly')
    p = np.asarray(spec['measured'], np.float64)
    if (p.ndim != 2 or p.shape[1] != 2 or len(p) < 2 or not np.isfinite(p).all() or (p[:, 0] < 0).any()
            or (np.diff(p[:, 0]) <= 0).any() or (p[:, 1] < 0).any() or (p[:, 1] >= 1).any()
            or (np.diff(p[:, 1]) > 0).any()):
        raise ValueError('limb_loss measured must be two or more [distance_px, fraction lost] pairs: distances >= 0 '
                         'and increasing, fractions in [0, 1) that do not grow with the distance')
    d, q = p[:, 0], np.log(np.maximum(p[:, 1], 1e-9))

    def loss(x):
        # Straight in log between measured points; before the first and after the last, the nearest segment goes on
        # (an exponential tail, which falls more slowly than a Gaussian one). A limb never takes more than all the light.
        k = int(np.clip(np.searchsorted(d, x) - 1, 0, len(d) - 2))
        return min(1.0, float(np.exp(q[k] + (x - d[k]) / (d[k + 1] - d[k]) * (q[k + 1] - q[k]))))
    return loss, (float(d[0]), float(d[-1])), 'measured on the frames'


def limb_margin(settings, guard):
    """``moon_guard_px`` against the light that the frames' blurred limb takes (``stack.limb_loss``, declared by the
    user: see "The limb margin" in docs/DEVELOP.md). The loss at the guard, the smallest guard where it is below
    :data:`LIMB_LOSS_LIMIT` (rounded up to 0.1 px) and a warning when the guard is smaller. It changes no pixel."""
    out = dict(moon_guard_px=guard, loss_limit=LIMB_LOSS_LIMIT)
    if 'limb_loss' not in settings:
        out.update(checked=False, warning=None,
                   note='stack.limb_loss is not declared, so moon_guard_px is not checked against the light that the '
                        'blurred limb takes; measure it on the frames ("The limb margin" in docs/DEVELOP.md)')
        return out
    loss, span, how = _loss_curve(settings['limb_loss'])
    if loss(0) <= LIMB_LOSS_LIMIT:
        best = 0.0
    else:
        lo, hi = 0.0, 1.0
        while hi <= 1000 and loss(hi) > LIMB_LOSS_LIMIT:
            lo, hi = hi, 2 * hi
        if hi > 1000:
            best = math.inf
        else:
            for _ in range(60):
                lo, hi = (lo, (lo + hi) / 2) if loss((lo + hi) / 2) <= LIMB_LOSS_LIMIT else ((lo + hi) / 2, hi)
            best = math.ceil(hi * 10 - 1e-6) / 10
    at = loss(guard)
    out.update(checked=True, declared=how, loss_at_guard=round(at, 4),
               recommended_moon_guard_px=best if math.isfinite(best) else None,
               extrapolated=bool(span and not all(span[0] <= v <= span[1] for v in (guard, best))), warning=None)
    if guard < best:
        where = (f'falls below {100 * LIMB_LOSS_LIMIT:g} % only at {best:.1f} px'
                 + (' (extrapolated beyond the measured distances)' if out['extrapolated'] else '')
                 if math.isfinite(best) else f'does not fall below {100 * LIMB_LOSS_LIMIT:g} %: measure farther out')
        out['warning'] = (
            f'moon_guard_px is {guard:g} px, but there the limb takes {100 * at:.1f} % of the light ({how}), and the '
            f'loss {where}. Each frame enters the stack from moon_guard_px of its own limb without that loss divided '
            'out; where several frames have their limb at nearly the same place their losses add up, and a detail '
            'filter draws a line parallel to the limb. Raise moon_guard_px'
            + (f' to at least {best:.1f}' if math.isfinite(best) else '') +
            ', or divide each frame by the loss of its own limb before stacking (the library does not do it). A wider '
            'guard widens the band without clean data beside a base Moon at the first or the last instant: run ael '
            'coverage again.')
    return out


def limb_loss_profile(near, clean, near_moon, clean_moon, *, reach_px=8.0, step_px=.5, clean_px=8.0, keep=None,
                      min_pixels=50):
    """The light that a frame's blurred limb takes, measured with the frames themselves.

    ``near`` and ``clean``: two frames of the same exposure, linear, on the same canvas (each stacked alone with
    ``moon_guard_px`` 0 and ``canvas`` "reference"); ``near_moon`` and ``clean_moon``: their Moons on that canvas,
    ``(x, y, radius)`` (the ``geometry.json`` of each). The Moon moves between them, so where ``clean`` shows a pixel at
    least ``clean_px`` from its own limb, ``1 - near/clean`` is the light that near's limb takes there. The ratio is
    the median of each ``step_px`` ring from near's limb out to ``reach_px``, divided by its median from ``reach_px``
    to ``reach_px + 4`` (both frames clean there). ``keep``: optional boolean mask of the pixels to use (pure corona:
    leave out prominences and the chromosphere, which the Moon covers or uncovers between the two frames).

    Returns ``dict(measured=[[distance_px, fraction lost], ...], pixels=[...], normalisation=...)``. ``measured`` is
    made never to grow with the distance (each value the largest loss measured at or beyond it) and is ready for
    ``stack.limb_loss: {"measured": ...}``."""
    a, b = np.asarray(near, np.float64), np.asarray(clean, np.float64)
    if a.shape != b.shape or a.ndim not in (2, 3):
        raise ValueError('near and clean must be two images of the same shape, (H, W) or (H, W, C), on one canvas')
    if a.ndim == 3:
        a, b = a.sum(axis=-1), b.sum(axis=-1)
    y, x = np.mgrid[:a.shape[0], :a.shape[1]].astype(np.float64)
    dn = np.hypot(x - float(near_moon[0]), y - float(near_moon[1])) - float(near_moon[2])
    dc = np.hypot(x - float(clean_moon[0]), y - float(clean_moon[1])) - float(clean_moon[2])
    ok = np.isfinite(a) & np.isfinite(b) & (b > 0) & (dc >= clean_px) & (dn > 0)
    if keep is not None:
        ok &= np.asarray(keep, bool)
    ratio = np.where(ok, a / np.where(ok, b, 1), np.nan)
    ref = ok & (dn > reach_px) & (dn <= reach_px + 4)
    if ref.sum() < min_pixels:
        raise ValueError(f'fewer than {min_pixels} pixels where both frames are clean ({reach_px:g}-{reach_px + 4:g} px '
                         'from the near limb): take two frames farther apart in time, or a wider mask')
    norm = float(np.median(ratio[ref]))
    rows, pixels = [], []
    for lo in np.arange(0, reach_px, step_px):
        sel = ok & (dn > lo) & (dn <= lo + step_px)
        if sel.sum() >= min_pixels:
            rows.append([round(float(lo + step_px / 2), 4), 1 - float(np.median(ratio[sel])) / norm])
            pixels.append(int(sel.sum()))
    if len(rows) < 2:
        raise ValueError('fewer than two rings with enough pixels the clean frame shows clear of its limb: take two '
                         'frames farther apart in time, or a wider mask')
    lost = np.maximum.accumulate(np.clip([r[1] for r in rows], 0, .999)[::-1])[::-1]
    return dict(measured=[[r[0], round(float(v), 5)] for r, v in zip(rows, lost)], pixels=pixels,
                normalisation=round(norm, 6))


def seam_advice(report, guard, fade, *, handover='gradual', entry='share'):
    """What to try, in the words of the recipe, for the lines of a seams report (:func:`ael.seams.judge`)."""
    if report['verdict'] in ('PASS', 'NOT JUDGED'):
        return []
    advice = []
    worst = report['worst']
    found = bool(report.get('lines_found'))
    if found and entry != 'share':
        advice.append('Set stack.entry to "share" and stack again. With "weight" every frame comes in from its own limb '
                      'and from the border of its sensor by a ramp of its weight, and a long exposure that comes in '
                      'where only short ones were takes the pixel over in a fraction of a pixel, however wide the ramp '
                      'is: widening stack.limb_fade_px cures it only when every frame has about the same exposure.')
    if found and handover != 'gradual' and any(r['probe'].startswith('exposure') for r in worst):
        advice.append('Where one exposure takes over from the next within a pixel or two (the lines shown by an '
                      '"exposure" probe): set stack.handover to "gradual" and stack again.')
    if found and entry == 'share' and fade < 12:
        advice.append(f'With stack.entry "share" the share of a frame rises along stack.limb_fade_px, which is {fade:g}: '
                      'set it to 12 and stack again.')
    corona = report.get('corona')
    if found and corona and not corona['lines_found']:
        advice.append('Every line is where the picture is not corona (the limb, the chromosphere, a prominence, beads): the '
                      'light does change there from frame to frame and the detail filters do not act on it. Nothing to '
                      'change in the recipe for them: tell the user where they are.')
    elif found and entry == 'share' and handover == 'gradual':
        advice.append('The recipe already brings every frame in by its share (stack.entry "share", stack.handover '
                      '"gradual"). A line that is left is a place where frames end or burn out within a pixel or two: open '
                      'effective_frames.npy where the line says, and tell the user where it is before any filter. Never '
                      'lower moon_guard_px below the declared limb loss to gain pixels.')
    if report.get('limb_fill'):
        advice.append(report['limb_fill'])
    advice.append('Do not move a threshold to move the line, and do not smooth or mask the filter layer over it: change '
                  'the weights and stack again. If a line stays, tell the user where it is and look at that place in '
                  'the strongest filter layer ("ael seams --against" compares that layer with the one of another recipe).')
    return advice


def seam_lines(report):
    """The seams verdict as lines of text for the person or agent that runs the stack."""
    if report['verdict'] == 'NOT JUDGED':
        return [f"seams: NOT JUDGED ({report.get('note', 'nothing to judge')}). This is not a pass."]
    head = (f"seams: {report['verdict']} · for frames that disagree by {100 * report['mismatch']:g} % the weights make a "
            f"fold of at most {100 * report['largest_fold']:.3f} % of the light across 1 px "
            f"(FAIL: {100 * report['fail_at']:g} % or more along {report['min_length_px']:g} px; "
            f"WARN: {100 * report['warn_at']:g} % or more along {report['min_length_px']:g} px)")
    out = [head]
    for r in report['worst'][:6]:
        where = (f", {r['outside_limb_px']:g} px outside the limb at {r['around_moon_deg']:g} deg" if 'outside_limb_px' in r
                 else f", around x={r['at_xy'][0]}, y={r['at_xy'][1]}")
        value = (f"the number of frames changes x{r['fold']:g} between neighbouring pixels" if r['kind'] == 'grain'
                 else f"up to {100 * r['fold']:.3f} % across {r['step_px']} px")
        out.append(f"  {r['level']} · {r['kind']} · {value}, {r['length_px']:g} px long{where} · shown by \"{r['probe']}\"")
    if report['lines_found'] > 6:
        out.append(f"  ... and {report['lines_found'] - 6} more in the receipt")
    corona = report.get('corona')
    if corona:
        out.append(f"seams, corona only: {corona['verdict']} · {corona['lines_found']} lines"
                   + (f", up to {100 * corona['largest_fold']:.3f} % across 1 px" if corona['lines_found'] else '')
                   + f" · {corona['left_out_pixels']} pixels of limb, chromosphere, prominences and beads left out "
                   f"(map {corona['map']})")
        for r in corona['worst'][:3]:
            where = (f", {r['outside_limb_px']:g} px outside the limb at {r['around_moon_deg']:g} deg" if 'outside_limb_px' in r
                     else f", around x={r['at_xy'][0]}, y={r['at_xy'][1]}")
            value = (f"the number of frames changes x{r['fold']:g} between neighbouring pixels" if r['kind'] == 'grain'
                     else f"up to {100 * r['fold']:.3f} % across {r['step_px']} px")
            out.append(f"  {r['level']} · {r['kind']} · {value}, {r['length_px']:g} px long{where} · shown by \"{r['probe']}\"")
    elif report.get('corona_not_judged'):
        out.append(f"seams, corona only: NOT JUDGED ({report['corona_not_judged']})")
    out += [f"  -> {a}" for a in report.get('what_to_do', [])]
    judged = corona['verdict'] if corona else report['verdict']
    if judged == 'FAIL':
        out.append('  The stack was written, but DO NOT FILTER IT YET: the detail filters would draw these lines. '
                   'See docs/SEAMS.md.')
    elif report['verdict'] == 'FAIL':
        out.append('  Every failing line is where the picture is not corona (limb, chromosphere, a prominence, beads): '
                   'the detail filters do not act there. Tell the user, and go on. See docs/SEAMS.md.')
    return out


def coverage_from_config(config_path):
    """The table of base instants for a stack recipe, without reading a pixel: run it before stacking and show it to
    the user, who chooses the base instant."""
    config_path = Path(config_path).resolve()
    cfg = json.loads(config_path.read_text())
    frames = cfg['frames']
    if not frames:
        raise ValueError('frames cannot be empty')
    settings = cfg.get('stack', {})
    guard = float(settings.get('moon_guard_px', 2))
    margin = limb_margin(settings, guard)
    centres, radii = moon_track(frames, [affine(f['reference_to_input']) for f in frames])
    rows, best = coverage_table(frames, centres, radii, guard)
    report = dict(frames=len(frames), lunar_motion_px=round(_track(frames, centres)[2], 2), moon_guard_px=guard,
                  base_instants=rows, fewest_empty_pixels=dict(base_instant=json.loads(_name(best['position'])), **best))
    if 'base_instant' in settings and not str(settings['base_instant']).startswith('ASK THE USER:'):
        base = resolve_base(settings['base_instant'], frames, centres, radii)
        report['recipe'] = dict(base_instant=base, empty_pixels_policy=settings.get('empty_pixels', 'stop'),
                                **base_coverage(centres, radii, base, guard))
        report['advice'] = (_ask_empty(frames, centres, radii, guard, base, report['recipe'])
                            if report['recipe']['empty_pixels'] else
                            f"With {base['how']} as the base instant no pixel of corona beside the Moon is left "
                            'without clean data.')
    else:
        report['advice'] = _ask_base(frames, centres, radii, guard)
    report['limb_margin'] = margin
    if margin['warning']:
        report['advice'] += ' The limb margin: ' + margin['warning']
    report['moon_radius'] = moon_radius_report(radii)
    if report['moon_radius']['warning']:
        report['advice'] = 'FIRST: ' + report['moon_radius']['warning'] + ' ' + report['advice']
    return report


def stack_from_config(config_path, out_dir, *, progress=print, _probe=False, _fields=None):
    """Run a frozen stack recipe. Relative paths resolve against the JSON file.

    Single optical train/ISO only. Mixed optics must be distortion-corrected
    before input; no free affine can replace a calibrated distortion model.

    ``stack.base_instant`` is required: the instant whose Moon the picture shows (see :func:`resolve_base`); ask the
    user. ``stack.empty_pixels`` says what to do when corona beside that Moon is left without clean data: ``"stop"``
    (default: nothing is stacked and the message says what to tell the user), ``"keep"`` (they stay without data) or
    ``"fill"`` (the corona of the frames that show them beside their own limb, from ``fill_min_distance_px`` of it,
    0 by default: observed light blurred by the limb, marked in ``limb_fill.npy``). The Moon of the base instant goes
    to ``geometry.json``; ``empty.npy`` marks what is left without data beside it.

    Seams (``docs/SEAMS.md``): while stacking, :class:`ael.seams.Provenance` follows the very weights of the stack and
    says where they would draw a line that the detail filters then show, for frames that disagree by
    ``stack.frame_mismatch`` (0.02: the most two frames disagree about the same pixel, as a fraction of the light).
    The verdict is printed, returned under ``seams`` and written to the receipt (gate ``no_seam_from_the_weights``);
    ``effective_frames.npy`` and ``seams.png`` are the maps to look at. A FAIL does not stop the stack: it says
    not to filter it yet. ``stack.seams: false`` turns the check off (it costs a few float32 maps of the canvas).
    """
    config_path = Path(config_path).resolve(); base = config_path.parent
    cfg = json.loads(config_path.read_text())
    def keys(obj, allowed, label):
        unknown = set(obj) - set(allowed.split())
        if unknown: raise ValueError(f'unknown {label} keys: {sorted(unknown)}')
    keys(cfg, 'frames geometry stack note', 'recipe')
    frames = cfg['frames']
    if not frames:
        raise ValueError('frames cannot be empty')
    if len({str(f.get('train', 'one')) for f in frames}) > 1 or len({f['iso'] for f in frames}) > 1:
        raise ValueError('stack one optical train and one ISO at a time')
    matrices = [affine(f['reference_to_input']) for f in frames]
    geo = EclipseGeometry.from_json(cfg['geometry'])
    if not np.isfinite(geo.sun_radius_px) or geo.sun_radius_px <= 0 or not np.isfinite(geo.sun_xy).all():
        raise ValueError('solar geometry must be finite with a positive radius')
    settings = cfg.get('stack', {})
    keys(settings, 'canvas taper_start handover entry edges match_frames inner_limit_core zone_colour band_sigma_px clouds hot_pixels defects moon_guard_px limb_fade_px '
                   'gain_e_per_dn read_noise_dn base_instant empty_pixels fill_min_distance_px limb_loss '
                   'seams frame_mismatch', 'stack')
    for f in frames:
        keys(f, 'path kind pattern iso train exposure_s black white dark flat transmission background flux_scale '
             'linearity_fraction reference_to_input moon_xy moon_radius_px cirrus_fraction time_s note', 'frame')
    canvas = settings.get('canvas', 'union')
    if canvas not in ('union', 'reference'):
        raise ValueError('canvas must be union or reference')
    taper_start = float(settings.get('taper_start', .8))
    if not 0 < taper_start < 1:
        raise ValueError('taper_start must be in (0,1)')
    # How an exposure gives way to the next shorter one across its taper. 'exposure': its weight stays proportional
    # to the exposure time and fades with the taper, so a frame eight times longer keeps most of the stack until the
    # last tenth of its range and the grain changes there within a few pixels. 'gradual': the taper adds to the
    # frame's variance instead, as much as one frame of the next shorter exposure has at the middle of the taper and
    # without limit at the ceiling (weight e(1-s) / ((1-s) + s e/e_next), s the taper's smoothstep), so the shorter
    # exposure takes over across the whole taper and the grain changes slowly. The filters that normalise by the
    # local noise draw a sudden change of grain as a contour along the corona's isophotes.
    handover = settings.get('handover', 'exposure')
    if handover not in ('exposure', 'gradual'):
        raise ValueError('handover must be exposure or gradual')
    ladder = sorted({float(f['exposure_s']) for f in frames})
    shorter = {e: max([s for s in ladder if s < e], default=None) for e in ladder}
    # How a frame comes in from its own borders (its limb plus the guard, the edge of its sensor, its burnt pixels).
    # 'weight': its weight rises along a ramp limb_fade_px long, from its limb only. A frame much heavier than the ones
    # already there (an exposure of 1/8 s where only bursts of 1/3200 s were) then takes the pixel over in a fraction of
    # a pixel, however long the ramp: the weights of all the frames that are starting carry the same factor, and it
    # cancels. 'share': where some frame is coming in, the SHARE of each frame is decided once all are known
    # (entry_shares): each one gets its level times the share it would have, so none can take over at once, and where
    # all come in together the weights are the ones of 'weight'. It keeps those pixels of every frame in memory.
    entry = settings.get('entry', 'weight')
    if entry not in ('weight', 'share'):
        raise ValueError('entry must be weight or share')
    # entry "share", at the edges of the sensors. "common": the stack has data only where the sensor of every frame has
    # it, so all the frames end together and none comes in alone; a ring as wide as the frames drifted is left without
    # data. "own": every frame comes in from its own edges (edge_levels) and the picture keeps that ring; where the
    # frames that reach farthest on two sides are not the same (a corner, when the drift was oblique) the border of
    # the data is a staircase of frame corners, and a short line stays there.
    edges = settings.get('edges', 'common')
    if edges not in ('common', 'own'):
        raise ValueError('edges must be common or own')
    band_sigma = float(settings.get('band_sigma_px', 0))
    if not np.isfinite(band_sigma) or band_sigma < 0:
        raise ValueError('band_sigma_px must be finite and >=0')
    if entry == 'share' and band_sigma:
        raise ValueError('entry "share" is not available with two bands (band_sigma_px > 0) yet')
    # Frames never agree exactly about the same place (the sky's transparency and brightness change, an exposure time
    # is a little off). With match_frames a first pass measures each frame against the stack of all, in coarse cells,
    # and the stack is then made with every frame divided by that smooth ratio (frame_fields).
    match = settings.get('match_frames', False)
    if 'zone_colour' in settings:
        zone_colour = settings['zone_colour']
        if not isinstance(zone_colour, dict):
            raise ValueError('zone_colour must be an object')
        keys(zone_colour, 'white_balance camera_to_linear_rgb', 'zone_colour')
        balance = np.asarray(zone_colour.get('white_balance', [1.,1.,1.]), np.float32)
        transform = np.asarray(zone_colour.get('camera_to_linear_rgb', np.eye(3)), np.float32)
        if balance.shape != (3,) or not np.isfinite(balance).all() or (balance <= 0).any():
            raise ValueError('zone_colour needs a positive white balance of three values')
        if transform.shape != (3,3) or not np.isfinite(transform).all():
            raise ValueError('zone_colour needs a finite colour matrix of shape 3x3')
    if not isinstance(match, bool):
        raise ValueError('match_frames must be true or false')
    if match and band_sigma:
        raise ValueError('match_frames is not available with two bands (band_sigma_px > 0) yet')
    gain = float(settings.get('gain_e_per_dn', 1))
    noise = float(settings.get('read_noise_dn', 3))
    guard = float(settings.get('moon_guard_px', 2))
    fade = float(settings.get('limb_fade_px', 4))
    if not np.isfinite([gain, noise, guard, fade]).all() or gain <= 0 or min(noise, guard) < 0 or fade <= 0:
        raise ValueError('finite gain >0, read noise >=0, moon guard >=0 and limb fade >0 required')
    margin = limb_margin(settings, guard)
    seams_on = settings.get('seams', True)
    if not isinstance(seams_on, bool):
        raise ValueError('seams must be true or false')
    mismatch_declared = 'frame_mismatch' in settings
    mismatch = float(settings.get('frame_mismatch', seams.DEFAULT_MISMATCH))
    if not np.isfinite(mismatch) or not 0 < mismatch < 1:
        raise ValueError('frame_mismatch is a fraction of the light: it must lie between 0 and 1')
    for f in frames:
        if 'moon_xy' not in f or 'moon_radius_px' not in f or len(f['moon_xy']) != 2 or \
                not np.isfinite([*f['moon_xy'], f['moon_radius_px']]).all() or float(f['moon_radius_px']) <= 0:
            raise ValueError('each frame needs its native moon_xy and moon_radius_px')
    policy = settings.get('empty_pixels', 'stop')
    if policy not in ('stop', 'keep', 'fill'):
        raise ValueError('empty_pixels must be stop, keep or fill')
    fill_from = float(settings.get('fill_min_distance_px', 0))
    if not np.isfinite(fill_from) or not 0 <= fill_from <= guard:
        raise ValueError('fill_min_distance_px must lie between 0 and moon_guard_px')
    centres, radii = moon_track(frames, matrices)
    moon_radius = moon_radius_report(radii)
    if 'base_instant' not in settings:
        raise ValueError(_ask_base(frames, centres, radii, guard))
    moon = resolve_base(settings['base_instant'], frames, centres, radii)
    planned = base_coverage(centres, radii, moon, guard)
    if planned['empty_pixels'] and policy == 'stop':
        raise ValueError(_ask_empty(frames, centres, radii, guard, moon, planned))
    if margin['warning']:
        progress('WARNING, the limb margin: ' + margin['warning'])
    if settings.get('clouds', False):
        if band_sigma <= 0 or any(not isinstance(f.get('transmission'), str) or
                                  'background' not in f or 'cirrus_fraction' not in f for f in frames):
            raise ValueError('clouds require two bands and frozen spatial transmission/background/cirrus per frame')
    hp = settings.get('hot_pixels', {})
    keys(hp, 'enabled dithered by_exposure threshold persistence read_noise_dn gain_e_per_dn', 'hot_pixels')
    if hp.get('enabled') and not hp.get('dithered'):
        raise ValueError('hot-pixel inference requires an explicitly confirmed dithered sequence')
    # Validate all inputs before creating any output. Stream them again for stacking.
    shapes, patterns = [], []
    for f in frames:
        v, r, pat = _prepare(f, base)
        if v.shape[:2] != tuple(geo.shape) and f is frames[0]:
            raise ValueError('geometry.shape must describe the first/reference input')
        if 'moon_xy' not in f or not np.isfinite(float(f['moon_radius_px'])) or float(f['moon_radius_px']) <= 0:
            raise ValueError('each frame needs its native moon_xy and moon_radius_px')
        if not np.isfinite(f['moon_xy']).all() or len(f['moon_xy']) != 2:
            raise ValueError('moon_xy must contain two finite coordinates')
        cirrus = float(f.get('cirrus_fraction', 0))
        if not np.isfinite(cirrus) or cirrus < 0:
            raise ValueError('cirrus_fraction must be finite and nonnegative')
        shapes.append(v.shape[:2]); patterns.append(None if pat is None else pat.tolist())
    del v, r
    if any(p != patterns[0] for p in patterns):
        raise ValueError('CFA patterns must agree within a train')
    shape, origin = union_canvas(shapes, matrices) if canvas == 'union' else (tuple(geo.shape), (0, 0))
    outgeo = geo.shifted(-origin[0], -origin[1], shape)
    hot = None
    if hp.get('enabled'):
        if len(set(shapes)) != 1:
            raise ValueError('hot-pixel inference requires equal native input shapes')
        # One plane at a time bounds memory. Sensor DN, not exposure-normalised. With ``by_exposure`` the frames of
        # each exposure (three or more) are searched on their own and a pixel found in any group leaves every frame:
        # a hot pixel of the long exposures does not show in the short ones, so it would never persist across all.
        groups = [list(range(len(frames)))]
        if hp.get('by_exposure'):
            by = {}
            for n, f in enumerate(frames):
                by.setdefault(float(f['exposure_s']), []).append(n)
            groups = [g for g in by.values() if len(g) >= 3]
        hot = []
        nplanes = 3 if patterns[0] is None else 4
        for k in range(nplanes):
            mask = None
            for group in groups:
                samples = []
                for n in group:
                    f = frames[n]
                    raw, pat = _read(f, base)
                    black = _field(f['black'], base, raw.shape, 'black')
                    white = _field(f['white'], base, raw.shape, 'white')
                    a = raw-black
                    a[raw >= black + float(f.get('linearity_fraction', .95))*(white-black)] = np.nan
                    p = a[..., k] if pat is None else a[k//2::2, k%2::2]
                    samples.append(p.copy())
                    del raw, a
                found = hot_pixel_mask(samples, threshold=float(hp.get('threshold', 6)),
                                       persistence=float(hp.get('persistence', .8)),
                                       read_noise_dn=float(hp.get('read_noise_dn', 3)),
                                       gain_e_per_dn=float(hp.get('gain_e_per_dn', 1)))
                mask = found if mask is None else mask | found
                del samples
            if mask is None:
                p = _read(frames[0], base)[0]
                mask = np.zeros((p.shape[0], p.shape[1]) if patterns[0] is None else (p[0::2, 0::2].shape), bool)
            hot.append(mask)
    # Defects of the sensor found elsewhere (dust shadows, from dithered frames): a boolean map at the resolution of one
    # colour plane (half the native size for a Bayer sensor), the same for every frame. Their pixels are left out of
    # every frame, never replaced; the other frames cover that part of the sky.
    if settings.get('defects'):
        bad = np.asarray(io.load_array(_path(base, settings['defects'])), bool)
        raw0, pat0 = _read(frames[0], base)
        planes = [raw0.shape[:2]]*3 if pat0 is None else [raw0[k//2::2, k%2::2].shape for k in range(4)]
        if bad.shape != tuple(planes[0]):
            raise ValueError(f'defects must be a boolean map of one colour plane, {list(planes[0])}')
        fit = [np.pad(bad, [(0, max(n-m, 0)) for n, m in zip(sh, bad.shape)])[:sh[0], :sh[1]] for sh in planes]
        hot = fit if hot is None else [h | f for h, f in zip(hot, fit)]
        del raw0
    out = Path(out_dir).resolve()
    if not _probe:
        if out.exists():
            raise FileExistsError(f'{out} exists: every run writes a new folder')
        if match and _fields is None and len(frames) > 1:
            progress('matching the frames: a first pass measures every frame against the stack of all')
            def first_pass(line):
                if str(line).startswith("stack "):
                    progress("match " + str(line)[6:])
            _fields = stack_from_config(config_path, out_dir, progress=first_pass, _probe=True)
        out.mkdir(parents=True, exist_ok=False)
    h, w = shape
    # Float64 accumulators avoid order-dependent loss in HDR exposure ladders.
    numerator = np.zeros((h,w,3), np.float64); denominator = np.zeros((h,w), np.float64)
    coarse_num = np.zeros_like(numerator) if band_sigma else None
    coarse_den = np.zeros_like(denominator) if band_sigma else None
    support_sum = np.zeros((h,w), np.float32); footprint_sum = np.zeros_like(support_sum)
    distance = np.full((h,w), -np.inf, np.float32)
    y, x = np.mgrid[:h,:w].astype(np.float32)
    x += origin[0]; y += origin[1]
    frame_reports = []
    # The surroundings of the Moon on the canvas, where the base instant is judged (and filled, if asked).
    bx0, by0, bx1, by1 = planned['box_xyxy']
    box = (slice(min(max(by0-origin[1], 0), h), min(max(by1-origin[1], 0), h)),
           slice(min(max(bx0-origin[0], 0), w), min(max(bx1-origin[0], 0), w)))
    fill = None
    if policy == 'fill':
        # Light, weight, observed support and sum of squared weights.
        fill = [np.zeros(numerator[box].shape, np.float64)] + [np.zeros(denominator[box].shape, np.float64) for _ in range(3)]
    # What makes each pixel (docs/SEAMS.md). With two bands the light is in the coarse one, so its weights are followed.
    trace = None
    if seams_on and len(frames) > 1 and not _probe:
        times = [f.get('time_s') for f in frames]
        timed = all(isinstance(t, (int, float)) and np.isfinite(t) for t in times) and len(set(times)) > 1
        trace = seams.Provenance((h, w), len(frames), order=times if timed else None,
                                 exposure=[float(f['exposure_s']) for f in frames])
    # entry "share": the pixels where some frame is coming in (from the geometry alone), kept for every frame.
    coming = common = None
    border_report = {}
    if entry == 'share' and len(frames) > 1:
        mask = np.zeros((h, w), bool)
        if edges == 'common':
            common, anywhere = np.ones((h, w), bool), np.zeros((h, w), bool)
        for i, (f, matrix, shp) in enumerate(zip(frames, matrices, shapes)):
            xx = matrix[0,0]*x+matrix[0,1]*y+matrix[0,2]
            yy = matrix[1,0]*x+matrix[1,1]*y+matrix[1,2]
            limb = np.hypot(x-float(centres[i][0]), y-float(centres[i][1]))-float(radii[i])
            if edges == 'common':
                inside = _sensor_support(xx, yy, shp, patterns[0] is not None)
                common &= inside; anywhere |= inside
                ramp = smoothstep(limb, guard, guard+fade)
            else:
                # Include the exact half-pixel boundary. edge_levels gives the leading frame
                # its full level even if its own geometric ramp is zero there.
                ramp = entry_ramp(limb, xx, yy, shp, guard, fade)
                mask |= (limb > guard) & (ramp == 0) & _sensor_support(xx, yy, shp, patterns[0] is not None)
            mask |= (ramp > 0) & (ramp < 1)
        del xx, yy, ramp, limb
        farthest = None
        if edges == 'common':
            mask &= common
            held, covered = int(common.sum()), int(anywhere.sum())
            if held < .9*covered:
                if not _probe:
                    out.rmdir()
                raise ValueError(f'entry "share" keeps only where the sensor of every frame has data (stack.edges "common"), '
                                 f'and that is {100*held/max(covered, 1):.0f} % of what the frames cover: some frame points '
                                 'elsewhere. Take it out, or set stack.edges to "own": every frame then comes in from its own '
                                 'edges, and the corners of the picture can keep a short line')
            border_report = dict(edges='common', pixels_left_without_data_at_the_border=covered-held)
            progress(f'entry by share: {covered-held} pixels at the border of the picture, where not every frame has data, '
                     'are left without data (stack.edges "common")')
            del anywhere, inside
        where = np.flatnonzero(mask)
        del mask
        if edges == 'own':
            # On each side, how far out the frame that reaches farthest is: among all the frames, whether or not their
            # sensor holds the pixel, so that nothing changes hands where a frame ends on another side (at a corner).
            xa, ya = x.reshape(-1)[where], y.reshape(-1)[where]
            farthest = np.full((4, where.size), -np.inf, np.float32)
            for matrix, shp in zip(matrices, shapes):
                deep = edge_depths(matrix[0,0]*xa+matrix[0,1]*ya+matrix[0,2], matrix[1,0]*xa+matrix[1,1]*ya+matrix[1,2],
                                   shp)
                np.maximum(farthest, deep, out=farthest)
            del xa, ya, deep
            border_report = dict(edges='own')
        need = where.size*len(frames)*24/2**30
        if need > ENTRY_MEMORY_GIB:
            if not _probe:
                out.rmdir()
            raise ValueError(f'entry "share" would keep {need:.1f} GiB ({where.size} pixels where some frame is coming in, '
                             f'{len(frames)} frames; the limit is {ENTRY_MEMORY_GIB:g}): shorten limb_fade_px or stack fewer '
                             'frames at a time')
        progress(f'entry by share: {where.size} pixels where some frame is coming in ({need:.2f} GiB kept)')
        coming = dict(where=where, weight=np.zeros((len(frames), where.size), np.float32),
                      ramp=np.zeros((len(frames), where.size), np.float32),
                      edge=np.zeros((len(frames), where.size), np.float32), farthest=farthest,
                      rgb=np.zeros((len(frames), where.size, 3), np.float32))
    # How much the frames disagree, measured on them: each one in coarse cells, to compare with the stack at the end.
    coarse = None
    if (seams_on or _probe) and len(frames) > 1 and not band_sigma:
        size = (max(w//MISMATCH_CELL_PX, 1), max(h//MISMATCH_CELL_PX, 1))
        coarse = dict(size=size, masks=[], frames=np.full((len(frames), size[1], size[0]), np.nan, np.float32))
    for index, (f, matrix) in enumerate(zip(frames, matrices)):
        progress(f"stack {index+1}/{len(frames)}: {Path(f['path']).name}")
        value, ratio, pat = _prepare(f, base)
        xx = (matrix[0,0]*x+matrix[0,1]*y+matrix[0,2]).astype(np.float32)
        yy = (matrix[1,0]*x+matrix[1,1]*y+matrix[1,2]).astype(np.float32)
        # Gain calibration keeps the original absolute support. The change in
        # edge weights must not propagate into the interior via a fitted field.
        rgb, support, footprint, taper, relative = _resample_frame(
            value, ratio, pat, xx, yy, hot, taper_start, None if _probe else common)
        if _fields is not None:
            rgb = rgb/cv2.resize(_fields['fields'][index], (w, h), interpolation=cv2.INTER_LINEAR)[..., None]
        d = np.hypot(x-float(centres[index][0]), y-float(centres[index][1]))-float(radii[index])
        if fill is not None:
            # This frame's corona up to its own limb, kept apart: it only goes where the stack is left with nothing.
            fw = np.where((support[box] >= .5) & (d[box] > fill_from),
                          support[box]*taper[box]*smoothstep(d[box], fill_from, guard+fade), 0)*float(f['exposure_s'])
            exp = float(f['exposure_s'])
            if handover == 'gradual' and shorter[exp]:
                fw = fw / (taper[box] + (1 - taper[box]) * exp / shorter[exp])
            fill[0] += fw[...,None]*np.nan_to_num(rgb[box])
            fill[1] += fw
            fill[2] += np.where(fw > 0, support[box], 0)
            fill[3] += fw.astype(np.float64)**2
        support = np.where(d > guard, support, 0)
        distance = np.maximum(distance, np.where(footprint >= .5, d, -np.inf))
        # The support threshold NEVER contains the limb ramp or exposure taper.
        support_sum += np.where(support >= .5, support, 0)
        footprint_sum += footprint
        if entry == 'share':
            # The frame steps back from its own burnt pixels along the same length, in space: where the brightness falls
            # within a pixel or two (a prominence, a bead) a taper of the brightness alone ends in a single pixel.
            burnt = (taper <= 0) & (footprint >= .5)
            if burnt.any():
                taper = taper*smoothstep(cv2.distanceTransform((~burnt).astype(np.uint8), cv2.DIST_L2, 5), 0, fade)
            ramp = smoothstep(d, guard, guard+fade)          # from the limb alone: the edges are dealt with apart
            if common is not None:
                wt = support*taper
                if relative is not None:
                    edge, fraction = relative
                    wt.flat[edge] = fraction*taper.flat[edge]
                # A partially observed sample still has to meet the original
                # absolute support requirement before it can carry any weight.
                wt[~((support >= .5) & (ramp > 0) & common)] = 0
            else:
                wt = np.where((support >= .5) & (footprint >= .5) & (ramp > 0), support*taper, 0).astype(np.float32)
            del burnt
        else:
            ramp = smoothstep(d, guard, guard+fade)
            wt = np.where(support >= .5, support*taper*ramp, 0).astype(np.float32)
        fine_weight = wt * float(f['exposure_s'])
        if handover == 'gradual' and shorter[float(f['exposure_s'])]:
            fine_weight = fine_weight / (taper + (1 - taper) * float(f['exposure_s']) / shorter[float(f['exposure_s'])])
        if band_sigma:
            good = (support >= .5) & (taper > 0)
            low = np.stack([normalized_gaussian(rgb[...,c], good, band_sigma, min_support=.01)
                            for c in range(3)], axis=-1)
            good &= np.isfinite(low).all(axis=-1)
            fine_weight = np.where(good, fine_weight, 0)
            low = np.nan_to_num(low)
            cirrus = float(f.get('cirrus_fraction', 0))
            lum = np.maximum((rgb[...,0]+2*rgb[...,1]+rgb[...,2])/4, 1e-6)
            eff = float(f['exposure_s'])*float(f.get('flux_scale',1))
            variance = (lum/(gain*eff)+(noise/eff)**2)/(4*np.pi*band_sigma**2)+(cirrus*lum)**2
            cw = np.where(good, wt/np.maximum(variance,1e-12), 0)
            coarse_num += cw[...,None]*low; coarse_den += cw
            rgb = rgb-low
        if coarse is not None:
            # Cells crossing a clipped prominence or the common sensor edge must
            # compare the same light twice. Keep one bit per sample until then.
            lum = (rgb[...,0]+2*rgb[...,1]+rgb[...,2])/4
            full = (fine_weight > 0) & (taper >= .999) & (d > guard+fade) & np.isfinite(lum)
            coarse['frames'][index] = _cell_means(lum, full, coarse['size'])
            coarse['masks'].append(np.packbits(full))
            del lum, full
        weighted_pixels = int((fine_weight>0).sum())
        if coming is not None:
            at = coming['where']
            kept = fine_weight.reshape(-1)[at]
            coming['weight'][index] = kept
            coming['ramp'][index] = np.where(kept > 0, ramp.reshape(-1)[at], 0)
            coming['edge'][index] = 1 if coming['farthest'] is None else edge_levels(
                edge_depths(xx.reshape(-1)[at], yy.reshape(-1)[at], value.shape[:2]), coming['farthest'], fade)
            coming['rgb'][index] = np.nan_to_num(rgb.reshape(-1, 3)[at])
            fine_weight.reshape(-1)[at] = 0          # decided below, once every frame is known
            del kept
        if trace is not None:
            trace.add(index, cw if band_sigma else fine_weight)
        numerator += fine_weight[...,None]*rgb
        denominator += fine_weight
        frame_reports.append(dict(observed_pixels=int((support>=.5).sum()), weighted_pixels=weighted_pixels))
    entry_report = dict(method=entry, **border_report)
    if common is not None and not _probe:
        entry_report.update(edge_weight='valid fraction of available support per plane',
                            edge_limit='Partial interpolation footprints can have higher noise. '
                                       'Absolute support still determines admission and frame matching.')
    if coming is not None:
        at = coming['where']
        exposure = np.array([float(f['exposure_s']) for f in frames], np.float64)[:, None]
        held = 0
        for lo in range(0, at.size, 250000):
            part = slice(lo, lo+250000)
            wgt = coming['weight'][:, part].astype(np.float64)
            level = entry_levels(coming['ramp'][:, part].astype(np.float64), coming['edge'][:, part].astype(np.float64),
                                 wgt, exposure)
            share = entry_shares(wgt, level)
            decided = (share*wgt.sum(0)).astype(np.float32)
            held += int(((level < 1) & (wgt > 0)).any(0).sum())
            pixels = at[part]
            numerator.reshape(-1, 3)[pixels] += np.einsum('nu,nuc->uc', decided.astype(np.float64),
                                                         coming['rgb'][:, part].astype(np.float64))
            denominator.reshape(-1)[pixels] += decided.sum(0, dtype=np.float64)
            if trace is not None:
                trace.add_at(pixels, decided)
            del wgt, level, share, decided
        entry_report.update(pixels_where_a_frame_comes_in=int(at.size), pixels_where_a_frame_was_held_back=held,
                            ramp_px=fade, kept_gib=round(at.size*len(frames)*24/2**30, 2))
        del coming
    valid = (support_sum >= .5) & (denominator > 0)
    result = numerator/np.maximum(denominator[...,None],1e-30)
    if band_sigma:
        valid &= coarse_den > 0
        result += coarse_num/np.maximum(coarse_den[...,None],1e-30)
    result[~valid] = np.nan
    result = result.astype(np.float32)
    mismatch_report = dict(declared=mismatch) if mismatch_declared else dict(assumed=mismatch)
    if coarse is not None:
        lum = (result[...,0]+2*result[...,1]+result[...,2])/4
        seen = valid & np.isfinite(lum)
        cells = np.empty_like(coarse['frames'])
        for k, packed in enumerate(coarse.pop('masks')):
            selected = np.unpackbits(packed, count=h*w).view(bool).reshape(h,w)
            cells[k] = _cell_means(lum, selected, coarse['size'])
            if (selected & ~seen).any():
                lost = cv2.resize((selected & ~seen).astype(np.float32), coarse['size'], interpolation=cv2.INTER_AREA)
                cells[k][lost > 0] = np.nan
        del selected, packed
        cy, cx = np.mgrid[:coarse['size'][1], :coarse['size'][0]].astype(np.float64)
        sx, sy = h/coarse['size'][1], w/coarse['size'][0]
        rr = np.hypot((cx+.5)*sy-.5-(geo.sun_xy[0]-origin[0]), (cy+.5)*sx-.5-(geo.sun_xy[1]-origin[1]))/geo.sun_radius_px
        if _probe:
            fields, rows = frame_fields(coarse['frames'], cells, [float(f['exposure_s']) for f in frames])
            before = frame_mismatch(coarse['frames'], cells, [float(f['exposure_s']) for f in frames],
                                    (rr >= MISMATCH_RING[0]) & (rr <= MISMATCH_RING[1]))
            return dict(fields=fields, measured_before=before['measured'],
                        frames=[dict(frame=Path(f['path']).name, **row) for f, row in zip(frames, rows)])
        found = frame_mismatch(coarse['frames'], cells, [float(f['exposure_s']) for f in frames],
                               (rr >= MISMATCH_RING[0]) & (rr <= MISMATCH_RING[1]), names=[Path(f['path']).name for f in frames])
        mismatch_report.update(found, where=f'{MISMATCH_RING[0]:g} to {MISMATCH_RING[1]:g} solar radii, cells of {MISMATCH_CELL_PX} px')
        mismatch_report['not_measured_in_ring'] = [row['frame'] for row in found['per_frame'] if row['scale'] is None]
        if mismatch_report['not_measured_in_ring']:
            mismatch_report['limitation'] = ('The ring cannot measure the residual for every frame. '
                                             'Inspect the shortest exposures separately beside the limb.')
        if found['measured'] is not None and not mismatch_declared:
            mismatch = max(mismatch, found['measured'])       # never less than what is assumed without a measurement
        left = [] if _fields is None else [r['frame'] for r in _fields['frames'] if r['matched'].startswith('no')]
        if left and not mismatch_declared and _fields.get('measured_before'):
            # Frames that could not be matched still disagree as they did: the match earns nothing for them.
            mismatch = max(mismatch, _fields['measured_before'])
            mismatch_report['kept_from_before_the_match'] = _fields['measured_before']
        del lum, seen, cells, coarse
    if _probe:
        raise ValueError('match_frames needs at least two frames and one band')
    mismatch_report['used'] = mismatch
    match_report = dict(asked=match, applied=_fields is not None)
    if _fields is not None:
        done = [r for r in _fields['frames'] if r['matched'] == 'yes']
        scaled = [r for r in _fields['frames'] if r['matched'] == 'one scale']
        left = len(frames)-len(done)-len(scaled)
        match_report.update(frames_matched=len(done), frames_matched_by_one_scale=len(scaled), frames_left_as_they_are=left,
                            smoothed_over_px=MATCH_SIGMA_CELLS*MISMATCH_CELL_PX, measured_before=_fields.get('measured_before'),
                            lowest=min((r['lowest'] for r in done+scaled), default=None),
                            highest=max((r['highest'] for r in done+scaled), default=None), frames=_fields['frames'])
        progress(f"frames matched: {len(done)} of {len(frames)} divided by their smooth ratio to the first stack and "
                 f"{len(scaled)} by one scale each, too faint for more ({match_report['lowest']} to {match_report['highest']})"
                 + (f"; {left} left as they are, with too little light where they overlap the others: for them the seams "
                    'verdict keeps what the frames disagreed by before the match' if left else ''))
        far = [r['frame'] for r in done if r['lowest'] < .9 or r['highest'] > 1.1]
        if far:
            match_report['more_than_10_percent'] = far
            progress(f"  {len(far)} of them differ from the stack by more than 10 % somewhere (usually the sky, far from the "
                     'Sun, brighter or darker in that frame): tell the user, and do not measure the sky on this stack')
    seam_report, seam_maps = None, {}
    if trace is not None:
        # What is not corona (limb, chromosphere, prominences, beads): the light there changes from frame to frame and
        # the detail filters do not act on it. A map given in the recipe (inner_limit_core.npy of an earlier
        # `ael filters`) is a fixed reference; without one the map is made from this very stack, and the receipt says so.
        core, core_map, core_why = None, None, None
        if settings.get('inner_limit_core'):
            core = np.asarray(io.load_array(_path(base, settings['inner_limit_core'])), bool)
            if core.shape != (h, w):
                raise ValueError(f'inner_limit_core must be a boolean map of the stack, {[h, w]}')
            core_map = 'given in the recipe (stack.inner_limit_core)'
        else:
            try:
                from .zones import inner_zones
                with_moon = dataclasses.replace(outgeo, moon_xy=(moon['xy'][0]-origin[0], moon['xy'][1]-origin[1]),
                                                moon_radius_px=moon['radius_px'])
                zone_rgb, zone_valid = result, valid
                if 'zone_colour' in settings:
                    # The automatic connectors judge the very same domain and colour space
                    # that develop.filters_from_config will use to classify the inner corona.
                    colour = settings['zone_colour']
                    balance = np.asarray(colour.get('white_balance', [1.,1.,1.]), np.float32)
                    transform = np.asarray(colour.get('camera_to_linear_rgb', np.eye(3)), np.float32)
                    zone_rgb = (result*balance) @ transform.T
                    positive = (zone_rgb[...,0]+2*zone_rgb[...,1]+zone_rgb[...,2])/4 > 0
                    zone_valid = valid & positive & ~with_moon.moon_mask(0)
                core = inner_zones(zone_rgb, zone_valid, with_moon, return_clean=False).core
                del zone_rgb, zone_valid
                core_map = 'made from this stack'
            except Exception as exc:                                         # noqa: BLE001  (no map: one verdict only)
                core_why = f'{type(exc).__name__}: {exc}'
        seam_report = trace.report(valid, mismatch, keep_map=True, protect=core,
                                   moon=(moon['xy'][0]-origin[0], moon['xy'][1]-origin[1], moon['radius_px']))
        if 'corona' in seam_report:
            import hashlib
            seam_report['corona']['map'] = core_map
            offset = np.hypot(x-moon['xy'][0], y-moon['xy'][1]) - moon['radius_px']
            inner = valid & (offset > 0) & (offset <= 30)
            count = int(inner.sum())
            excluded = int((inner & core).sum())
            seam_report['corona']['inner_30px'] = dict(observed=count, protected=excluded,
                                                       protected_fraction=excluded/count if count else None)
            del offset, inner
            seam_report['corona']['core_sha256'] = hashlib.sha256(np.ascontiguousarray(core, bool)).hexdigest()
        else:
            seam_report['corona_not_judged'] = core_why or 'no map of what is not corona'
        del core
        seam_maps = dict(effective_frames=np.where(valid, trace.effective_frames(), 0).astype(np.float32),
                         fold=seam_report.pop('fold', None))
        seam_report['weights_followed'] = 'coarse band' if band_sigma else 'stack'
        del trace
    alpha = np.where(valid, smoothstep(distance, guard, guard+fade), 0).astype(np.float32)
    # The base instant on the data: what is left without clean data beside its Moon and, if asked, the corona that the
    # frames show there beside their own limb.
    yb, xb = np.mgrid[box[0], box[1]].astype(np.float32)
    dbase = np.hypot(xb+origin[0]-moon['xy'][0], yb+origin[1]-moon['xy'][1])-moon['radius_px']
    empty_box = (dbase > 0) & ~valid[box] & (footprint_sum[box] > 0)
    if common is not None:
        empty_box &= common[box]
    found = int(empty_box.sum()); filled = np.zeros_like(empty_box)
    if fill is not None:
        filled = empty_box & (fill[1] > 0)
        result[box][filled] = (fill[0][filled]/fill[1][filled][:,None]).astype(np.float32)
        valid[box] |= filled
        denominator[box][filled] = fill[1][filled]
        support_sum[box][filled] = fill[2][filled]
        if seam_maps.get('effective_frames') is not None:
            seam_maps['effective_frames'][box][filled] = fill[1][filled]**2 / fill[3][filled]
        if filled.any():
            # The explicit fill policy asks for observed light up to the displayed limb.
            # Do not let the rectangular search box clip the alpha transition.
            outside = np.hypot(x-moon['xy'][0], y-moon['xy'][1]) > moon['radius_px']
            alpha[outside & valid] = 1
    empty = np.zeros((h,w), bool); empty[box] = empty_box & ~filled
    limb_fill = np.zeros((h,w), bool); limb_fill[box] = filled
    outgeo = dataclasses.replace(outgeo, moon_xy=(moon['xy'][0]-origin[0], moon['xy'][1]-origin[1]),
                                 moon_radius_px=moon['radius_px'])
    files = {}
    for name, a in [('linear', result), ('valid', valid), ('support', support_sum),
                    ('coverage', footprint_sum), ('weight', denominator.astype(np.float32)), ('alpha', alpha),
                    ('empty', empty), ('limb_fill', limb_fill)]:
        p = out/f'{name}.npy'; np.save(p,a); files[name] = p
    if seam_maps.get('effective_frames') is not None:
        p = out/'effective_frames.npy'; np.save(p, seam_maps['effective_frames']); files['effective_frames'] = p
    if seam_maps.get('fold') is not None:
        files['seams_png'] = seams.seams_png(out/'seams.png', seam_maps['fold'], seam_report['fail_at'])
    files['tiff'] = io.save_tiff(out/'linear.tif', result, description='Linear sensor RGB in DN/s; invalid pixels NaN')
    outgeo.to_json(out/'geometry.json'); files['geometry'] = out/'geometry.json'
    inputs = {'config':config_path}
    for n,f in enumerate(frames):
        inputs[f'frame_{n}'] = _path(base,f['path'])
        for key in ('black','white','dark','flat','transmission','background'):
            if isinstance(f.get(key),str): inputs[f'{key}_{n}'] = _path(base,f[key])
    colour = np.nanmedian(result[valid],axis=0) if valid.any() else np.zeros(3)
    gates = {'observed_support': bool(valid.any()), 'nothing_outside_data': bool(np.isnan(result[~valid]).all()),
             'no_empty_pixels_beside_base_moon': not bool(empty.any())}
    if margin['checked']:
        gates['moon_guard_beyond_declared_limb_loss'] = margin['warning'] is None
    if seam_report is None:
        seam_report = dict(gate='seams', verdict='NOT JUDGED', passed=None, worst=[], lines_found=0,
                           note='turned off (stack.seams is false)' if not seams_on else 'one frame: no frames to change')
    if int(filled.sum()):
        # The patch taken from frames beside their own limb is made apart from the weights that were followed.
        seam_report['limb_fill'] = (f'{int(filled.sum())} pixels beside the Moon were filled from frames within the guard '
                                    'of their own limb: the border of that patch is a change of frames that was not '
                                    'followed. Look at it in the strongest filter layer.')
        if seam_report['verdict'] == 'PASS':
            seam_report['verdict'] = 'WARN'
        if seam_report.get('corona', {}).get('verdict') == 'PASS':
            seam_report['corona']['verdict'] = 'WARN'
    gates['one_moon_radius'] = moon_radius['one_radius']
    if not moon_radius['one_radius']:
        # A wrong radius is an error inside a frame, which the weights do not show: no verdict of this stack is a pass.
        if seam_report['verdict'] == 'PASS':
            seam_report['verdict'] = 'WARN'
        if seam_report.get('corona', {}).get('verdict') == 'PASS':
            seam_report['corona']['verdict'] = 'WARN'
    if seam_report.get('corona', {}).get('passed') is not None:
        gates['no_seam_in_the_corona'] = bool(seam_report['corona']['passed'])
    if seam_report['passed'] is not None:
        gates['no_seam_from_the_weights'] = bool(seam_report['passed'])
    for verdict in [seam_report] + ([seam_report['corona']] if 'corona' in seam_report else []):
        verdict['clean_pass'] = verdict['verdict'] == 'PASS'
    if 'corona' not in seam_report:
        seam_report.setdefault('corona_not_judged', seam_report.get('note', 'no zone map'))
    seam_report['what_to_do'] = seam_advice(seam_report, guard, fade, handover=handover, entry=entry)
    if mismatch_report.get('measured') is not None:
        said = (f"frames: where they overlap they disagree by {100 * mismatch_report['measured']:.1f} % of the light (5th to 95th "
                f"percentile, {mismatch_report['frames_measured']} of {len(frames)} frames measured against the stack). "
                + ('The seams verdict uses the declared ' if mismatch_declared else 'The seams verdict uses ')
                + f"{100 * mismatch:g} %.")
        progress(said)
        if not mismatch_declared and mismatch_report['measured'] > 1.5 * seams.DEFAULT_MISMATCH:
            seam_report['what_to_do'].insert(0, (
                f"The frames disagree by {100 * mismatch_report['measured']:.1f} %, more than the {100 * seams.DEFAULT_MISMATCH:g} % "
                'that is assumed without a measurement, so every fold is that much larger. '
                + ('They were matched already (stack.match_frames): what is left changes within a frame at a scale finer than '
                   f'{MATCH_SIGMA_CELLS * MISMATCH_CELL_PX:g} px, or is in frames with too little light to be measured.'
                   if _fields is not None else
                   'Set stack.match_frames to true and stack again: every frame is then divided by its smooth ratio to the '
                   'stack of all, and what is left is measured again.')))
    if moon_radius['warning']:
        seam_report['what_to_do'].insert(0, 'First of all: ' + moon_radius['warning'])
        progress('moon: WARN · ' + moon_radius['warning'])
    for line in seam_lines(seam_report):
        progress(line)
    base_report = dict(moon, canvas_xy=list(outgeo.moon_xy), empty_pixels_policy=policy, planned_from_geometry=planned,
                       empty_pixels_found=found, filled_from_frames_beside_their_limb=int(filled.sum()),
                       empty_pixels_left=int(empty.sum()))
    receipt = io.write_receipt(out/'receipt.json', product='linear stack', inputs=inputs, outputs=files,
        parameters=dict(recipe=cfg, canvas=canvas, canvas_shape=[h, w], origin_reference_xy=origin, frames=frame_reports,
                        base_instant=base_report, moon_radius=moon_radius, limb_margin=margin, entry=entry_report,
                        frame_mismatch=mismatch_report, match_frames=match_report, seams=seam_report,
                        hot_pixels_per_plane=[] if hot is None else [int(a.sum()) for a in hot],
                        defects=settings.get('defects'),
                        median_rgb_dn_per_s=colour.tolist(), colour_region='all valid pixels, unbalanced sensor RGB'),
        gates=gates, notes='One train/ISO. Frozen registration and calibrations. No automatic cloud fitting. '
        'Coverage is geometric, support excludes saturation. No saturated-pixel reconstruction. '
        'No absolute photometry, uncertainty budget or scientific validation implied. '
        'The Moon in geometry.json is the one of the base instant. empty.npy: corona beside it left without data. '
        'limb_fill.npy: corona taken from frames that show it within the guard of their own limb (blurred by the limb). '
        'seams: what the weights would draw for per-frame brightness errors in the tested patterns only; it does not see '
        'errors inside a frame, nor anything done after the stack (docs/SEAMS.md).')
    if not valid.any():
        raise ValueError(f'no observed output pixels; diagnostics retained at {receipt}')
    if policy == 'stop' and empty.any():
        raise ValueError(f'{int(empty.sum())} pixels beside the base Moon have no usable observation after stacking. '
                         f'Inspect saturation, support and the choice of base instant. Diagnostics retained at {receipt}')
    return dict(files={k:str(v) for k,v in files.items()},receipt=str(receipt),shape=shape,limb_margin=margin,
                seams={k: seam_report.get(k) for k in ('verdict', 'passed', 'largest_fold', 'mismatch', 'lines_found',
                                                        'what_to_do', 'note', 'limb_fill', 'corona', 'clean_pass',
                                                        'corona_not_judged') if k in seam_report}
                      | dict(worst=seam_report['worst'][:5]),
                base_instant={k: base_report[k] for k in ('how', 'position', 'canvas_xy', 'radius_px', 'empty_pixels_policy',
                                                          'empty_pixels_found', 'filled_from_frames_beside_their_limb',
                                                          'empty_pixels_left')})
