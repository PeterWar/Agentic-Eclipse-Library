"""Seams: the line a stack draws where it changes, all at once, the frames that make each pixel.

A stack is a weighted mean of frames that never agree exactly: by a percent or two on the image this was learnt on
(sky, transparency, an error in an exposure time or in a black level, the light each frame loses beside its own
limb). Where every frame keeps its share of the weight, that disagreement is a smooth tint and nobody sees it.
Where the shares change within a pixel or two along a curve (a count of "clean" frames, a hard cut on the distance
to the limb or on saturation, the border of a frame, the edge of a mask), the stack keeps a fold of a few tenths
of a percent along that curve. The linear image and the display base look clean. The detail filters equalise local
contrast, so they draw the fold as a fine line as bright as the real detail of the corona.

Two things are needed at once: frames that disagree, and shares that change abruptly. Moving the threshold moves
the line. The cure is at the weights: every source enters and leaves through one continuous curve, and whatever
is physically invalid (under the Moon, saturated, without data) stays at zero.

This module looks at the **cause**, without looking at the picture:

* :class:`Provenance` goes along with any weighted stack (``add(index, weight)`` for every frame, with the very
  weights of the stack). It keeps the effective number of frames per pixel and stacks a few *labels* instead of
  the pixels: each frame is given a brightness error (by its place in time, by its exposure, at random) and the
  result is the picture the recipe would make of a perfectly smooth scene. Any structure in it is made by the
  recipe.
* :func:`judge` measures the folds of those pictures and says where the stack would draw a line, and how strong,
  for a declared disagreement between frames.
* :func:`share_turnover` is an upper bound when every weight map can be kept: no per-frame errors can make a
  larger fold, in any direction.

And at the **effect**, on any image or filter layer: :func:`limb_folds` unrolls the surroundings of the Moon and
measures the fold along the radius all around, arc by arc, so that a line parallel to the limb is found wherever
it is and not only where the last one was. It judges a **change**, not an image: a real image is full of real lines
along the limb (the chromosphere, a prominence, a star, the rim of the disc) that read like a seam or far more. Given
the same image from another recipe or from the previous version, what both share cancels and what is left is what the
change did. Alone, it only lists candidates.

What this does **not** see: errors that vary inside a frame (the light lost beside its limb, registration,
non-linearity near the ceiling), what happens after the stack (a fusion of two telescopes, a mask, a layer made on
an older base) and any pattern of disagreement other than the ones it tries. A PASS means "none of the tested
patterns makes a line", not "no seam". Thresholds come from one image (the 2026 eclipse, 440 px per solar radius).
See ``docs/SEAMS.md``.
"""
from __future__ import annotations

import math

import cv2
import numpy as np
from scipy import ndimage as ndi

__all__ = ["FOLD_FAIL", "FOLD_WARN", "IMAGE_WARN", "GRAIN_WARN", "STEPS", "MIN_LENGTH",
           "DEFAULT_MISMATCH", "EDGE_PX", "Provenance", "fold_maps", "lines", "judge", "share_turnover",
           "limb_folds", "seams_png"]

FOLD_FAIL = 0.003        # across 1 px, fraction of the light: where lines were marked by eye on the 2026 image
FOLD_WARN = 0.001        # the side accepted by eye read 0.0005 to 0.0009 (rms)
IMAGE_WARN = 0.0015      # on an image (not a probe) the corona's own texture reads up to this across 1 px
BORROW_PX = 1.0          # a distance without reference is judged against the nearest one that has it, this far at most
GRAIN_WARN = 1.5         # the effective number of frames changing by this factor between neighbouring pixels
STEPS = (1, 2, 4)        # px across which a fold is measured; only the fold across 1 px is judged
MIN_LENGTH = 30          # px: a seam is a line; anything shorter is not judged as one
DEFAULT_MISMATCH = 0.02  # the most two frames disagree about the same pixel, as a fraction of the light
EDGE_PX = 2              # the first pixels beside missing data are not judged (the filters' inner limit keeps them out)


def _unit_range(v):
    """``v`` moved and scaled to the range [-0.5, 0.5]; ``None`` when all its values are the same."""
    v = np.asarray(v, np.float64)
    span = float(v.max() - v.min())
    return (v - v.min()) / span - 0.5 if span > 0 else None


class Provenance:
    """What makes each pixel of a weighted stack, gathered while stacking.

    ``frames``: how many. ``order``: one number per frame that grows with the time it was taken (its index, when not
    given). ``exposure``: one exposure time per frame, if they differ. ``random``: how many random labellings to
    add. ``exposure_groups``: at most this many groups of exposures (neighbouring exposures are put together when
    there are more).

    Call ``add(index, weight)`` once per frame with the weight map the stack uses for it (the same array: exposure,
    saturation taper, limb ramp, footprint, everything). Then:

    * ``effective_frames()``: (sum w)^2 / sum w^2, how many frames make each pixel. Look at it: a curve in this map
      is a place to investigate, where the recipe changes its frames.
    * ``probes()``: the weighted mean, with those same weights, of each label. Every label spans one unit over the
      frames, so a probe is the picture the recipe makes of a flat scene when the frames disagree by one unit in
      that pattern, and its fold times the real disagreement is the fold of the stack:

      - ``time``: the error grows steadily from the first frame to the last (a drift of the sky or of the
        transparency, the Moon uncovering the corona);
      - ``exposure <t> s``, one per exposure: the frames of that exposure against all the others (an error in an
        exposure time, in the black level, in the linearity); its probe is the share of that exposure;
      - ``random <k>``: every frame on its own (a passing cloud, a registration error), half up and half down.

    * ``report(...)``: :func:`judge` on the probes and on the effective frames.

    Nothing here reads a pixel of the image, so the verdict does not depend on the corona. It costs one float32 map
    of the canvas per label (``1 + exposures - 1 + random``) plus two."""

    def __init__(self, shape, frames: int, *, order=None, exposure=None, random: int = 2, exposure_groups: int = 8,
                 seed: int = 20261203):
        self.shape = tuple(shape)
        self.frames = int(frames)
        if self.frames < 1:
            raise ValueError("frames must be at least 1")
        if int(random) < 0 or int(exposure_groups) < 2:
            raise ValueError("random must be >= 0 and exposure_groups >= 2")
        labels, derived = {}, None
        if self.frames > 1:
            o = np.arange(self.frames) if order is None else np.asarray(order, np.float64)
            if o.shape != (self.frames,) or not np.isfinite(o).all():
                raise ValueError("order must hold one finite number per frame")
            s = _unit_range(o)
            labels["time"] = _unit_range(np.arange(self.frames)) if s is None else s
            if exposure is not None:
                e = np.asarray(exposure, np.float64)
                if e.shape != (self.frames,) or not np.isfinite(e).all() or (e <= 0).any():
                    raise ValueError("exposure must hold one positive number per frame")
                values = np.unique(e)
                if len(values) > 1:
                    groups = [g for g in np.array_split(values, min(len(values), int(exposure_groups))) if len(g)]
                    names = [f"exposure {g[0]:g} s" if len(g) == 1 else f"exposures {g[0]:g} to {g[-1]:g} s"
                             for g in groups]
                    for name, g in zip(names[:-1], groups[:-1]):
                        labels[name] = np.isin(e, g).astype(np.float64)
                    # The shares of all the exposures add up to one, so the last one is what the others leave.
                    derived = (names[-1], names[:-1])
            rng = np.random.default_rng(seed)
            for k in range(int(random)):
                lab = rng.choice([-0.5, 0.5], self.frames)
                if abs(lab.sum()) == 0.5 * self.frames:          # all the same sign: no frame against another
                    lab[0] = -lab[0]
                labels[f"random {k + 1}"] = lab
        self.labels = labels
        self._derived = derived
        self._sw = np.zeros(self.shape, np.float32)
        self._sw2 = np.zeros(self.shape, np.float32)
        self._num = {k: np.zeros(self.shape, np.float32) for k in labels}
        self._seen = np.zeros(self.frames, bool)

    def add(self, index: int, weight) -> None:
        w = np.asarray(weight)
        if w.shape != self.shape:
            raise ValueError(f"weight must have the shape of the stack, {self.shape}")
        if not 0 <= index < self.frames or self._seen[index]:
            raise ValueError("each frame is added once, with its index")
        self._seen[index] = True
        w = np.where(np.isfinite(w) & (w > 0), w, 0).astype(np.float32)
        self._sw += w
        self._sw2 += w * w
        for k, lab in self.labels.items():
            if lab[index]:
                self._num[k] += w * np.float32(lab[index])

    def add_at(self, flat_index, weights) -> None:
        """Weights that could only be decided once every frame was seen (``stack.entry: "share"``).

        ``flat_index``: indices into the flattened canvas, each one once. ``weights``: one row per frame,
        ``(frames, len(flat_index))``. They add to what :meth:`add` gave those pixels (give them zero there)."""
        idx = np.asarray(flat_index)
        w = np.asarray(weights)
        if w.shape != (self.frames, idx.size):
            raise ValueError("weights must be (frames, pixels)")
        if not self._seen.all():
            raise ValueError("add every frame before add_at")
        w = np.where(np.isfinite(w) & (w > 0), w, 0).astype(np.float32)
        self._sw.reshape(-1)[idx] += w.sum(0)
        self._sw2.reshape(-1)[idx] += (w * w).sum(0)
        for k, lab in self.labels.items():
            self._num[k].reshape(-1)[idx] += (w * lab.astype(np.float32)[:, None]).sum(0)

    @property
    def weighted(self):
        return self._sw > 0

    def effective_frames(self):
        return np.where(self.weighted, self._sw ** 2 / np.maximum(self._sw2, 1e-37), 0).astype(np.float32)

    def probes(self):
        den = np.maximum(self._sw, 1e-37)
        out = {k: np.where(self.weighted, v / den, np.nan).astype(np.float32) for k, v in self._num.items()}
        if self._derived is not None:
            name, others = self._derived
            out[name] = (1 - sum(out[k] for k in others)).astype(np.float32)
        return out

    def report(self, valid=None, mismatch: float = DEFAULT_MISMATCH, *, protect=None, **kw) -> dict:
        """The verdict of :func:`judge` on the weights that were added.

        ``protect``: a boolean map of what is not corona (the core of the inner limit: limb, chromosphere,
        prominences, beads; :func:`ael.zones.inner_zones`). With it the result has a second verdict, ``corona``, judged
        without those pixels: the detail filters do not act on them, and the light there does change from frame to
        frame. The first verdict stays what it was: everything that has weight."""
        if not self._seen.all():
            raise ValueError("some frames were never added")
        ok = self.weighted if valid is None else (np.asarray(valid, bool) & self.weighted)
        probes, frames = self.probes(), self.effective_frames()
        out = judge(probes, ok, mismatch, effective_frames=frames, **kw)
        out["frames"] = self.frames
        if protect is not None:
            core = np.asarray(protect, bool)
            if core.shape != self.shape:
                raise ValueError(f"protect must have the shape of the stack, {self.shape}")
            c = judge(probes, ok & ~core, mismatch, effective_frames=frames, **{k: v for k, v in kw.items() if k != "keep_map"})
            out["corona"] = dict(verdict=c["verdict"], passed=c["passed"], lines_found=c["lines_found"], worst=c["worst"][:12],
                                 largest_fold=c.get("largest_fold", 0.0), judged_pixels=c["judged_pixels"],
                                 left_out_pixels=int((ok & core).sum()))
            if c.get("note"):
                out["corona"]["note"] = c["note"]
        return out


def fold_maps(m, valid=None, steps=STEPS) -> dict:
    """The fold of a map across ``steps`` pixels: ``{step: array}``.

    For each step ``h`` it is the largest curvature, in any direction, of the nine samples at ``-h, 0, +h`` along
    the rows and the columns (the larger eigenvalue, in absolute value, of their second differences), and 0 where
    one of the nine is missing. A sharp step of height s reads s (up to 1.25 s when it crosses the grid
    diagonally); a groove one pixel wide and g deep reads 2 g; a smooth bend reads the same whatever its direction."""
    a = np.asarray(m, np.float32)
    ok = np.isfinite(a) if valid is None else (np.asarray(valid, bool) & np.isfinite(a))
    a = np.where(ok, a, 0)
    out = {}
    for h in steps:
        h = int(h)
        f = np.zeros(a.shape, np.float32)
        if min(a.shape) > 2 * h:
            c = (slice(h, -h), slice(h, -h))
            up, down = slice(None, -2 * h), slice(2 * h, None)
            fxx = a[c[0], up] - 2 * a[c] + a[c[0], down]
            fyy = a[up, c[1]] - 2 * a[c] + a[down, c[1]]
            fxy = (a[down, down] - a[down, up] - a[up, down] + a[up, up]) / 4
            fold = np.abs((fxx + fyy) / 2) + np.sqrt(((fxx - fyy) / 2) ** 2 + fxy ** 2)
            good = ok[c] & ok[c[0], up] & ok[c[0], down] & ok[up, c[1]] & ok[down, c[1]] \
                & ok[down, down] & ok[down, up] & ok[up, down] & ok[up, up]
            f[c] = np.where(good, fold, 0)
        out[h] = f
    return out


def lines(fold, threshold: float, min_length: float = MIN_LENGTH) -> list:
    """The connected sets of pixels whose fold reaches ``threshold`` and that are at least ``min_length`` px long.

    Gaps of up to two pixels are bridged; the length is the diagonal of the box that holds the set. Each:
    ``length_px``, ``pixels``, ``peak``, ``at_xy`` (the pixel of the peak) and ``box_xyxy`` (end excluded).
    Longest first."""
    hot = np.asarray(fold) >= threshold
    if not hot.any():
        return []
    lab, _ = ndi.label(ndi.binary_dilation(hot, structure=np.ones((3, 3), bool)), structure=np.ones((3, 3), bool))
    out = []
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        hgt, wid = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        length = float(math.hypot(hgt, wid))
        if length < min_length:
            continue
        part = np.where((lab[sl] == k) & hot[sl], np.asarray(fold)[sl], -1)
        j = int(np.argmax(part))
        y, x = divmod(j, wid)
        out.append(dict(length_px=round(length, 1), pixels=int(((lab[sl] == k) & hot[sl]).sum()),
                        peak=float(part.flat[j]), at_xy=[int(sl[1].start + x), int(sl[0].start + y)],
                        box_xyxy=[int(sl[1].start), int(sl[0].start), int(sl[1].stop), int(sl[0].stop)]))
    return sorted(out, key=lambda r: -r["length_px"])


def judge(probes: dict, valid, mismatch: float = DEFAULT_MISMATCH, *, steps=STEPS, fail_at: float = FOLD_FAIL,
          warn_at: float = FOLD_WARN, min_length: float | None = None, edge_px: int = EDGE_PX,
          moon=None, effective_frames=None, grain_warn: float = GRAIN_WARN, keep_map: bool = False) -> dict:
    """Where a recipe would draw a seam, from its probes (:meth:`Provenance.probes`).

    ``mismatch``: the most two frames of the stack disagree about the same pixel, as a fraction of the light (0.02
    when it was not measured). The predicted fold is ``mismatch`` times the fold of each probe.

    * FAIL: a line whose predicted fold across 1 px reaches ``fail_at`` (0.3 % of the light).
    * WARN: the same from ``warn_at`` (0.1 %); or, with ``effective_frames``, a line where the number of frames
      changes by ``grain_warn`` times or more between neighbouring pixels (the grain changes there; not set by eye).
    * NOT JUDGED: fewer than two frames, or no pixel left to judge. ``passed`` is then ``None``: a control that
      measured nothing has not passed.

    A line is at least ``min_length`` px long (30; with ``moon``, a fifteenth of its radius, 8 at least). Nothing is
    judged within ``edge_px`` px of missing data (plus the step), nor inside ``moon``: ``(x, y, radius)`` of the
    Moon the picture shows. With it each line is placed around the Moon: degrees clockwise from the top of the
    image, and px outside the limb.

    ``worst`` lists the lines, strongest first, with the probe that shows each one; ``peaks`` has the largest
    predicted fold of every probe and step, line or not. The folds across 2 and 4 px are reported there and not
    judged: a broad fold is a soft bend, and on the image where the thresholds were set one of 0.8 % across 4 px
    did not show in the strongest detail layer. With ``keep_map``, ``fold`` is the predicted fold across 1 px, the
    largest over the probes (:func:`seams_png`)."""
    if not np.isfinite(mismatch) or mismatch < 0:
        raise ValueError("mismatch must be finite and >= 0")
    steps = sorted({1, *(int(h) for h in steps)})
    ok = np.asarray(valid, bool)
    if min_length is None:
        min_length = MIN_LENGTH if moon is None else max(8.0, round(float(moon[2]) / 15))
    base = dict(gate="seams", mismatch=mismatch, fail_at=fail_at, warn_at=warn_at, grain_warn_at=grain_warn,
                min_length_px=min_length, steps_px=[int(h) for h in steps], step_judged_px=1, edge_px=edge_px,
                tested=sorted(probes), not_tested="errors inside a frame, anything after the stack, other patterns")

    def not_judged(note):
        return dict(base, verdict="NOT JUDGED", passed=None, worst=[], lines_found=0, peaks={}, judged_pixels=0,
                    note=note)

    if not probes:
        return not_judged("one frame: no frames to change")
    if not ok.any():
        return not_judged("no pixel with weight")
    if moon is not None:
        yy, xx = np.ogrid[:ok.shape[0], :ok.shape[1]]
        ok = ok & ((xx - float(moon[0])) ** 2 + (yy - float(moon[1])) ** 2 > float(moon[2]) ** 2)
    if edge_px > 0:
        ok = ndi.binary_erosion(ok, structure=np.ones((3, 3), bool), iterations=int(edge_px), border_value=1)
    if not ok.any():
        return not_judged("no pixel left to judge away from missing data")
    total = np.zeros(ok.shape, np.float32)
    found, peaks, judged = [], {}, 0
    for name, m in probes.items():
        for h, f in fold_maps(m, ok, steps).items():
            f *= np.float32(mismatch)
            peaks[f"{name}|{h} px"] = round(float(f.max()), 6)
            if h != 1:
                continue
            np.maximum(total, f, out=total)
            for level, thr in (("FAIL", fail_at), ("WARN", warn_at)):
                for ln in lines(f, thr, min_length):
                    found.append(dict(level=level, kind="fold", probe=name, step_px=1, fold=round(ln["peak"], 6),
                                      **{k: ln[k] for k in ("length_px", "pixels", "at_xy", "box_xyxy")}))
    grain = None
    if effective_frames is not None:
        n = np.where(ok, np.asarray(effective_frames, np.float32), 0)
        ratio = np.ones(ok.shape, np.float32)
        for axis in (0, 1):
            a, b = [slice(None)] * 2, [slice(None)] * 2
            a[axis], b[axis] = slice(1, None), slice(None, -1)
            a, b = tuple(a), tuple(b)
            both = (n[a] > 0) & (n[b] > 0)
            r = np.where(both, np.maximum(n[a], n[b]) / np.maximum(np.minimum(n[a], n[b]), 1e-6), 1)
            ratio[a] = np.maximum(ratio[a], r)
            ratio[b] = np.maximum(ratio[b], r)
        got = n[ok]
        grain = dict(min=round(float(got.min()), 2), median=round(float(np.median(got)), 2),
                     max=round(float(got.max()), 2), largest_step=round(float(ratio.max()), 3))
        for ln in lines(ratio, grain_warn, min_length):
            found.append(dict(level="WARN", kind="grain", probe="effective frames", step_px=1,
                              fold=round(ln["peak"], 3), **{k: ln[k] for k in ("length_px", "pixels", "at_xy", "box_xyxy")}))
    # A FAIL line is also a WARN line: keep the strongest reading of each place (same probe and step).
    seen, worst = set(), []
    for r in sorted(found, key=lambda r: (r["level"] != "FAIL", r["kind"] != "fold", -r["fold"])):
        key = (r["probe"], r["step_px"], tuple(r["at_xy"]))
        if key in seen:
            continue
        seen.add(key)
        if moon is not None:
            dx, dy = r["at_xy"][0] - float(moon[0]), r["at_xy"][1] - float(moon[1])
            r["around_moon_deg"] = round(float(np.degrees(np.arctan2(dx, -dy)) % 360), 1)
            r["outside_limb_px"] = round(float(math.hypot(dx, dy) - float(moon[2])), 1)
        worst.append(r)
    verdict = "FAIL" if any(r["level"] == "FAIL" for r in worst) else "WARN" if worst else "PASS"
    out = dict(base, verdict=verdict, passed=verdict != "FAIL", worst=worst[:24], lines_found=len(worst), peaks=peaks,
               largest_fold=max(v for k, v in peaks.items() if k.endswith("|1 px")) if peaks else 0.0,
               judged_pixels=int(ok.sum()), effective_frames=grain)
    if keep_map:
        out["fold"] = total
    return out


def share_turnover(weights, steps=STEPS) -> dict:
    """An upper bound, when every weight map can be kept: ``{step: map}``.

    ``weights``: the weight maps of all the frames (a sequence that can be read twice, such as a list). The share of
    a frame is its weight over the sum. The map is half the sum over the frames of the fold of each share, measured
    as :func:`fold_maps` measures it (the largest curvature in any direction, the diagonals too). Times the
    mismatch, no per-frame brightness errors within plus or minus half the mismatch can make a larger fold there,
    whatever their pattern: the probes of :class:`Provenance` can only read less. It is reached where all the
    shares bend across the same curve, which is what a seam is; where they bend in different directions the largest
    possible fold is smaller than this. Zero where one of the nine samples has no weight."""
    total = None
    for w in weights:
        w = np.where(np.isfinite(w) & (np.asarray(w) > 0), w, 0).astype(np.float64)
        total = w.copy() if total is None else total + w
    if total is None:
        raise ValueError("no weights")
    ok = total > 0
    inv = np.where(ok, 1 / np.maximum(total, 1e-300), 0)
    steps = [int(h) for h in steps]
    out = {h: np.zeros(total.shape, np.float64) for h in steps}
    for w in weights:
        p = np.where(np.isfinite(w) & (np.asarray(w) > 0), w, 0) * inv
        for h, f in fold_maps(p, ok, steps).items():
            out[h] += f
    return {h: (v / 2).astype(np.float32) for h, v in out.items()}


def seams_png(path, fold, fail_at: float = FOLD_FAIL):
    """The predicted fold as an 8-bit picture of the whole canvas: black none, white ``fail_at`` or more."""
    a = np.clip(np.nan_to_num(np.asarray(fold, np.float32)) / fail_at, 0, 1)
    if not cv2.imwrite(str(path), (a * 255 + .5).astype(np.uint8)):
        raise OSError(f"could not write {path}")
    return path


def _arc(ang, arc):
    a0, a1 = (float(v) % 360 for v in arc)
    return (ang >= a0) & (ang < a1) if a0 < a1 else (ang >= a0) | (ang < a1)


def limb_folds(image, moon, *, against=None, valid=None, protect=None, relative: bool = True, reach_px: float = 30.0,
               from_px: float = 3.0, arc_deg: float = 6.0, steps=STEPS, fail_at: float | None = None,
               warn_at: float | None = None, reference_arc=None, exclude_arcs=(), radial_step_px: float = 0.25,
               angle_step_deg: float = 0.1, min_arc_deg: float = 4.0) -> dict:
    """Lines parallel to the Moon's limb in an image or a filter layer, all around and at every distance.

    The surroundings of the Moon are unrolled (angle, clockwise from the top of the image; distance outside the limb)
    and the fold is the second difference along the radius, across each of ``steps`` px, of the mean over ``arc_deg``
    degrees of limb. A streamer crosses the limb and averages out; a line that follows the limb stays.

    **A real image is full of real lines along the limb** (the chromosphere, a prominence, a star, the rim of the
    disc), and they read like a seam, often far stronger. So there are two uses:

    * ``against`` given — the same image made by another recipe or in the previous version, on the same canvas:
      **the change is judged**. What both versions share cancels exactly, and what is left is what the recipe did.
      A line is *introduced* where the fold changed by more than the threshold and the new image has the larger
      fold, or a fold of the opposite sign that is itself above the threshold (``sign_flip``: a bright line turned
      dark is a new line); it is *removed* where the old one had it. Verdict FAIL / WARN / PASS on the introduced
      lines (``worst``); the removed ones are listed in ``removed`` (that is how a cure is shown).
    * the image alone: the lines found are **candidates** (verdict ``CANDIDATES``, ``passed`` is ``None``). Each may
      be real structure or a seam. It is a seam if the stack's own verdict (:func:`judge`) shows a line there, or if
      it moves or vanishes when the recipe changes.

    ``image``: (H, W) or (H, W, 3). ``moon``: ``(x, y, radius)`` on that canvas. ``protect``: an optional map of what
    is not corona (limb, chromosphere, prominences, beads), left out like missing data. Thresholds:

    * ``relative`` (linear light): the logarithm of the luminance is measured, so the fold is a fraction of the
      light. Only the fold across 1 px is judged: the stronger level from ``fail_at`` (0.3 %), the weaker from
      ``warn_at`` (0.1 % for a change, 0.15 % on an image alone, whose own texture reads that much). Across 2 and
      4 px the bend of the corona itself reads more than a seam would, so those are only reported.
    * ``reference_arc`` ``(from_deg, to_deg)``, an arc that you accept by eye (any image or layer, any units): at
      each distance and step, the weaker level is above the largest fold of that arc and the stronger above twice
      it. The arc is read on ``against`` when there is one, else on the image.

    A layer in display levels needs ``relative=False`` and either a reference arc or your own ``fail_at`` and
    ``warn_at`` (across 1 px). ``exclude_arcs``: arcs left out, each ``(from_deg, to_deg)``.

    A line: the fold stays above the threshold over at least ``min_arc_deg`` degrees in a row, at some distance from
    ``from_px`` out (closer in, the edge of the disc itself reads high everywhere). Nothing is read within about
    3 px of missing data, plus the step: where the data starts 2 px outside the limb, the first reading is at 6 px.
    ``worst`` says where: angles, distance, step and value. NOT JUDGED (``passed`` is ``None``) when no threshold
    can be set, no sample could be measured, or the reference arc has no data at a distance where the rest of the
    surroundings has, nor within 1 px of it (a line there would have no threshold): a control that measured nothing
    has not passed. A distance without reference beside one that has it is judged against that neighbour's threshold
    (the rows are closer than a pixel; never a neighbour closer in than ``from_px``), and
    ``samples_on_borrowed_threshold`` counts those samples.
    ``judged_fraction`` says how much of the surroundings had data and a threshold; ``maps`` has the judged fold for
    every step (distance x angle; the change when there is ``against``), ``distance_px`` and ``angle_deg`` its axes."""
    def luminance(img):
        a = np.asarray(img, np.float32)
        if a.ndim == 3:
            a = (a[..., 0] + 2 * a[..., 1] + a[..., 2]) / 4 if a.shape[-1] >= 3 else a[..., 0]
        if a.ndim != 2:
            raise ValueError("image must be (H, W) or (H, W, 3)")
        return a

    a = luminance(image)
    ok = np.isfinite(a) if valid is None else (np.asarray(valid, bool) & np.isfinite(a))
    if protect is not None:
        ok &= ~np.asarray(protect, bool)
    if relative:
        ok &= a > 0
    b = None
    if against is not None:
        b = luminance(against)
        if b.shape != a.shape:
            raise ValueError("against must be the same canvas as the image")
        ok &= np.isfinite(b)
        if relative:
            ok &= b > 0
    mx, my, mr = (float(v) for v in moon)
    steps = [int(h) for h in steps]
    dist = np.arange(-1.0, reach_px + max(steps) + radial_step_px / 2, radial_step_px)
    ang = np.arange(0.0, 360.0, angle_step_deg)
    t = np.radians(ang)[None, :]
    rr = (mr + dist)[:, None]
    xs = (mx + rr * np.sin(t)).astype(np.float32)
    ys = (my - rr * np.cos(t)).astype(np.float32)
    # A sample counts when the 4 x 4 pixels it is interpolated from all have data.
    core = ndi.binary_erosion(ok, structure=np.ones((3, 3), bool))
    den = cv2.remap(core.astype(np.float32), xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    good = den > 0.999
    keep = np.ones(len(ang), bool)
    for arc in exclude_arcs:
        keep &= ~_arc(ang, arc)
    width = max(1, int(round(arc_deg / angle_step_deg)))
    cover = ndi.uniform_filter1d(good.astype(np.float32), size=width, axis=1, mode="wrap")

    def folds(img):
        v = np.where(ok, np.log(np.where(ok, img, 1.0)) if relative else img, 0).astype(np.float32)
        num = cv2.remap(v, xs, ys, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        sm = ndi.uniform_filter1d(np.where(good, num, 0), size=width, axis=1, mode="wrap")
        mean = np.where(cover > 0.8, sm / np.maximum(cover, 1e-6), np.nan)
        out = {}
        for h in steps:
            q = int(round(h / radial_step_px))
            f = np.full(mean.shape, np.nan, np.float32)
            f[q:-q] = mean[:-2 * q] - 2 * mean[q:-q] + mean[2 * q:]
            f[:, ~keep] = np.nan
            out[h] = f
        return out, (float(np.nanmax(np.abs(mean))) if np.isfinite(mean).any() else 0.0)

    new, scale = folds(a)
    old = None
    if b is not None:
        old, scale_old = folds(b)
        scale = max(scale, scale_old)
    maps = new if old is None else {h: new[h] - old[h] for h in steps}
    judged = (dist >= from_px) & (dist <= reach_px)
    run = max(1, int(round(min_arc_deg / angle_step_deg)))
    thresholds, how = {}, None
    if reference_arc is not None:
        sel = _arc(ang, reference_arc) & keep
        how = "reference arc"
        for h, f in (new if old is None else old).items():
            ref = np.where(sel[None, :], np.abs(f), np.nan)
            ref = np.where(np.isfinite(ref).any(axis=1), np.nanmax(np.nan_to_num(ref, nan=-1.0), axis=1), np.nan)
            # Never below the rounding of the unrolling itself, or a perfectly flat layer would be all lines.
            ref = np.maximum(ref, 1e-5 * max(scale, 1e-30))
            thresholds[h] = (ref, 2 * ref)
    elif 1 in maps and (relative or (fail_at is not None and warn_at is not None)):
        how = "fraction of the light across 1 px" if relative else "given, across 1 px"
        fa = FOLD_FAIL if fail_at is None else float(fail_at)
        wa = (FOLD_WARN if old is not None else IMAGE_WARN) if warn_at is None else float(warn_at)
        thresholds[1] = (np.full(len(dist), wa), np.full(len(dist), fa))
    # A distance where the reference arc has no data, beside one where it has: the unrolled rows are closer than a
    # pixel and read almost the same pixels, so it is judged against the threshold of the nearest distance that has
    # one, up to BORROW_PX away, and those samples are counted. Farther than that it has no threshold. Nothing is
    # borrowed from closer in than from_px, where the edge of the disc reads high.
    borrowed = 0
    if reference_arc is not None:
        for h, (warn_thr, fail_thr) in list(thresholds.items()):
            have = np.nonzero(np.isfinite(warn_thr) & (dist >= from_px))[0]
            lacking = np.nonzero(~np.isfinite(warn_thr) & judged & np.isfinite(maps[h]).any(axis=1))[0]
            if not len(have) or not len(lacking):
                continue
            warn_thr, fail_thr = warn_thr.copy(), fail_thr.copy()
            for i in lacking:
                j = have[int(np.argmin(np.abs(dist[have] - dist[i])))]
                if abs(dist[j] - dist[i]) <= BORROW_PX + 1e-6:
                    warn_thr[i], fail_thr[i] = warn_thr[j], fail_thr[j]
                    borrowed += int(np.isfinite(maps[h][i]).sum())
            thresholds[h] = (warn_thr, fail_thr)
    # A sample is judged only where there is a threshold for its distance.
    measured = {h: np.isfinite(maps[h]) & judged[:, None] for h in thresholds}
    counted = {h: int((measured[h] & np.isfinite(thresholds[h][0])[:, None]).sum()) for h in thresholds}
    orphan = {h: dist[(measured[h] & ~np.isfinite(thresholds[h][0])[:, None]).any(axis=1)] for h in thresholds}
    cells = int(judged.sum()) * int(keep.sum())
    base = dict(gate="limb_folds", judged="the change against another version" if old is not None else "the image alone",
                relative=relative, thresholds=how, arc_deg=arc_deg, steps_px=steps,
                steps_judged=sorted(thresholds), from_px=from_px, reach_px=reach_px, min_arc_deg=min_arc_deg,
                reference_arc=list(reference_arc) if reference_arc is not None else None,
                exclude_arcs=[list(a) for a in exclude_arcs],
                samples_judged=sum(counted.values()), samples_on_borrowed_threshold=borrowed,
                judged_fraction=round(max(counted.values()) / cells, 4) if counted and cells else 0.0)
    extra = dict(distance_px=dist, angle_deg=ang, maps=maps)

    def not_judged(note):
        return dict(base, verdict="NOT JUDGED", passed=None, worst=[], lines_found=0, removed=[], lines_removed=0,
                    note=note, **extra)

    if not thresholds:
        return not_judged("no threshold: give a reference_arc accepted by eye, or fail_at and warn_at across 1 px")
    if not any(m.any() for m in measured.values()):
        return not_judged("no sample to judge beside the Moon")
    if reference_arc is not None and not any(np.isfinite(thr[0][judged]).any() for thr in thresholds.values()):
        return not_judged("the reference arc has no data")
    for h in sorted(orphan):
        if len(orphan[h]):
            return not_judged(f"the reference arc has no data from {orphan[h].min():g} to {orphan[h].max():g} px outside the limb "
                              f"(fold across {h} px), nor within {BORROW_PX:g} px of there, where the rest of the surroundings "
                              "has: a line there would have no threshold. Choose an arc with data at every distance, or "
                              "leave those distances out (from_px, reach_px) and say so")
    found = []
    for h, (warn_thr, fail_thr) in thresholds.items():
        f = maps[h]
        for level, thr in (("FAIL", fail_thr), ("WARN", warn_thr)):
            over = np.abs(f) > np.maximum(thr, 1e-12)[:, None]
            over &= np.isfinite(f) & judged[:, None] & np.isfinite(thr)[:, None]
            for i in np.nonzero(over.any(axis=1))[0]:
                row = over[i]
                lab, _ = ndi.label(np.concatenate([row, row]))
                done = set()
                for sl in ndi.find_objects(lab):
                    s0, s1 = sl[0].start, sl[0].stop
                    if s0 >= len(row) or (s1 - s0) < run or (s0 % len(row)) in done:
                        continue
                    done.add(s0 % len(row))
                    idx = np.arange(s0, min(s1, s0 + len(row))) % len(row)
                    j = idx[int(np.nanargmax(np.abs(f[i, idx])))]
                    r = dict(level=level, step_px=h, distance_px=round(float(dist[i]), 2),
                             from_deg=round(float(ang[idx[0]]), 1), to_deg=round(float(ang[idx[-1]]), 1),
                             arc_deg=round(len(idx) * angle_step_deg, 1), fold=round(float(f[i, j]), 6),
                             threshold=round(float(thr[i]), 6), at_deg=round(float(ang[j]), 1))
                    if old is not None:
                        # Along the arc, which version has the fold: the line is the new one's or the old one's.
                        fn = float(np.nanmean(np.abs(new[h][i, idx])))
                        fo = float(np.nanmean(np.abs(old[h][i, idx])))
                        # A bright line turned into a dark one (or the reverse) is not a line removed: the new
                        # version has a line of its own there, whenever its fold alone is above the threshold.
                        sn, so = float(np.nanmean(new[h][i, idx])), float(np.nanmean(old[h][i, idx]))
                        flip = bool(sn * so < 0 and abs(sn) > float(thr[i]))
                        r.update(fold_new=round(fn, 6), fold_old=round(fo, 6), introduced=bool(fn > fo or flip),
                                 sign_flip=flip)
                    found.append(r)

    def one_per_place(rows):
        """One entry per place: the strongest reading among neighbouring distances and levels."""
        kept = []
        for r in sorted(rows, key=lambda r: (r["level"] != "FAIL", -abs(r["fold"]))):
            if any(abs(r["distance_px"] - q["distance_px"]) <= 1.0 and r["step_px"] == q["step_px"]
                   and abs((r["at_deg"] - q["at_deg"] + 180) % 360 - 180) <= max(r["arc_deg"], q["arc_deg"]) / 2
                   for q in kept):
                continue
            kept.append(r)
        return kept

    if old is None:
        worst = one_per_place(found)
        for r in worst:
            r["level"] = "strong" if r["level"] == "FAIL" else "faint"
        if not worst:
            return dict(base, verdict="PASS", passed=True, worst=[], lines_found=0, removed=[], lines_removed=0, **extra)
        return dict(base, verdict="CANDIDATES", passed=None, worst=worst[:40], lines_found=len(worst), removed=[],
                    lines_removed=0,
                    note="lines along the limb on the image alone: each may be real structure (the chromosphere, a "
                         "prominence, a star, the rim of the disc) or a seam. It is a seam if the verdict of the stack "
                         "shows a line there, or if it changes with the recipe: give the other version as 'against'.",
                    **extra)
    worst = one_per_place([r for r in found if r["introduced"]])
    removed = one_per_place([r for r in found if not r["introduced"]])
    verdict = "FAIL" if any(r["level"] == "FAIL" for r in worst) else "WARN" if worst else "PASS"
    return dict(base, verdict=verdict, passed=verdict != "FAIL", worst=worst[:40], lines_found=len(worst),
                removed=removed[:40], lines_removed=len(removed), **extra)
