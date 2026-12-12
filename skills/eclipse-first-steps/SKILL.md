---
name: eclipse-first-steps
description: >-
  First establish the user's goal in their language, without asking again when it is explicit.
  Then take the lead when someone brings their own total-solar-eclipse photos — look at what they have,
  then propose the path step by step: calibrate (if there are calibration frames), linearise and stack,
  open a layered 16-bit Photoshop project, and start with the three most useful corona filters
  (NRGF, WOW, isotropic ACHF). Use it whenever a user says they photographed an eclipse,
  has eclipse RAW files, asks "where do I start", "help me process my eclipse", "what can I do with this
  library", or has just cloned the Agentic Eclipse Library without a precise task.
---

# First steps with someone's own eclipse photos

If the goal is missing, first ask in the user's language what they want to do. Offer short choices:
process eclipse photos, continue an existing image, make an animation, or explore the library.
If they are unsure, offer to inspect the files they identify and recommend a starting point.
**Do not ask again when the user has already given a goal.** Ask only for missing information needed
for the next step. An animation or a question about the library does not automatically require RAW stacking.

For an explicit RAW-to-Photoshop request, follow this path. Explain what you found and show the complete
canvas after each meaningful stage. Cure each defect where it starts and regenerate dependent products.

| Step | What you propose | What the user gets |
|---|---|---|
| 0 | Look at the folder | A short table of what they have and what is missing |
| 1 | Calibrate (only if there are calibration frames) | Frames without the camera's own patterns |
| 2 | Linearise and stack | One linear image: brightness proportional to the light that arrived |
| 3 | Open the Photoshop project | A layered 16-bit file they can start working in |
| 4 | The three most useful filters first | The corona's structure, as layers they can switch on and off |

For an explicit processing request, name the next action and begin the inventory. For a missing goal,
use the short choices above; do not present the whole processing recipe as an assumed decision.

**Ask for the base instant before you stack.** During totality the Moon
crosses the Sun, so a picture shows the Moon of ONE instant: its disc, and the prominences and beads beside it.
The corona comes from every frame. Ask the user which instant is the base of the picture: second contact, the
middle of totality, third contact, or one frame. Do not choose for them. Then:

1. Write it in the recipe (`stack.base_instant`: `"first"`, `"middle"`, `"last"`, `{"frame": name}`,
   `{"position": p}` or `{"moon_xy": [x, y]}`) and run `ael coverage --config stack.json`. It reads no pixel and
   lists, for every base instant, how many pixels of corona beside the limb no frame shows clear of its own limb.
2. **If there are empty pixels, tell the user where and how many, and let them choose:**
   - another base instant (the middle of totality leaves the fewest: only where the limb slides sideways; the
     first or the last instant leaves a band about `moon_guard_px` wide along half the limb);
   - keep their Moon and take there the corona of the frames a few seconds away, up to their own limb
     (`stack.empty_pixels: "fill"`). It is observed light, blurred by the limb, marked in `limb_fill.npy` and
     declared in the receipt: an artistic licence, to be said in the caption. Show the Moon at its true size with
     `"moon_margin_px": 0` in the filters recipe. The filled pixels are darker than the corona beside them (the
     limb takes about a quarter of the light at 1 px) and a detail filter can draw a line there: look at the
     first pixels beside the Moon in each filter layer and tell the user what you see (`docs/DEVELOP.md`);
   - keep their Moon and leave the band without data (`"keep"`): the 2 px margin that `ael filters` keeps
     around the Moon hides it, and the Moon is drawn that much larger.
3. `ael stack` stops with this same advice when `stack.base_instant` is missing, or when it finds empty pixels and
   nothing was decided (`stack.empty_pixels` is `"stop"` by default). Never work around the stop: it is the question.

The Photoshop and PixInsight connectors do not ask: they take the middle of the Moon's path over the chosen frames.

## Step 0 · Look before proposing

Read the metadata of every file (`ael.calibrate.read_raw`, or `exiftool`) and present a table:

- **Camera, lens, focal length, ISO, exposure time, timestamp** of each frame. Read exposure durations
  from metadata and check them against the sequence; a filename such as `0.5` need not mean 0.5 seconds. The EXIF can lie (an adapted lens
  reports 50 mm and f/0): measure the scale from the Sun's radius in pixels when you can.
- **Which frames are totality** (between second and third contact) and which are partial phases, diamond ring
  or Baily's beads. Group the totality frames by exposure: that is the exposure ladder.
- **Calibration frames**, if any: darks (same exposure, ISO and a similar sensor temperature), flats (same lens,
  focus and orientation, taken before anything moved), bias.
- **Where and when** they observed. With the site and the time (from GPS, EXIF or the user), the Sun's centre and
  celestial north come from the ephemeris instead of being guessed.

- **Files that are already demosaiced** (FITS or TIFF converted from SER or RAW by another program): check whether
  the samples of each colour at its own Bayer site are still the untouched raw values (compare with the SER or RAW,
  or test which channel matches at each site). If they are, extract the mosaic and stack it as `kind: "bayer"`, not
  as `"rgb"`: stacked as RGB without dithering, the demosaicing pattern adds up coherently and the detail filters
  show a regular 2 px crosshatch. A vertical flip (`ROWORDER`, SER → FITS) changes the pattern: RGGB becomes GBRG
  when the height is even. (Field report by Eduardo Piñas, issue #12.)
- **Exposure per frame, not per series.** In a ramp of video sequences the first frame (or two) of each sequence
  can still carry the exposure of the one before, and headers can say nothing (`EXPTIME = 0`): check the level of
  every frame inside its sequence before trusting a label. (Same report.)

Ask only the questions that block the next step (usually: "do you have darks or flats?" and "where did you
observe?"). Answer in the user's language.

## Step 1 · Calibrate (if there are calibration frames)

- Darks: master dark per exposure and ISO; check the temperatures.
- Flats: `ael.calibrate.master_flat` (with `fine_sensor_factor` for the fine sensitivity pattern of the sensor).
- Check the Bayer pattern of the RAW (RGGB or another) on the data itself, not only in the metadata.
- **No calibration frames?** Say what that means — dust spots and vignetting stay, hot pixels are removed
  statistically only with supported dithering — and go on. Never invent a flat. A data-derived response
  is an experimental calibration hypothesis requiring separate controls, not a generic dust-removal tool
  (`docs/FIELD_LESSONS.md`).

Details and traps: `skills/apilatge-imatges-eclipsi/SKILL.md` (in Catalan).

## Step 2 · Linearise and stack

Everything downstream depends on this step. The image must stay **linear**: black level subtracted, white
balance as channel ratios, no camera tone curve, no gamma, no export from a raw converter.

- **Measure where each camera stops being linear**: compare two exposures of the same scene; their ratio is flat
  until the sensor clips. Use 95 % of the level where it breaks as the ceiling; above it a pixel is not data.
- **Register on the corona, not on the Moon.** The Moon moves across the Sun during totality (about 0.6″ per
  second in 2026); aligning on the lunar edge smears the corona. A rigid alignment on a ring of corona (1.3–3
  lunar radii) after removing the radial gradient works.
- **The Sun's centre**: from the ephemeris if you have site and time; otherwise the Moon's centre at
  mid-totality. Do not trust the symmetry of the corona: its bright streamers biased it by 20 px in one test.
- **The Moon**: one instant, the base instant the user chose, with its real limb (`ael.geometry.fit_limb`, on
  linear intensity). The union of the Moon's positions in all frames leaves an irregular black stain, and their
  intersection a lens. `ael stack` writes the Moon of the base instant in its `geometry.json`; use that one in
  every later step.
- **The Moon has one size: use a single radius in reference pixels, scaled to each frame as described below**, the one measured on the shortest
  exposures, where nothing burns. Each frame keeps its own `moon_xy`. On a long exposure the inner corona spills
  over the limb and the dark disc measures smaller (10 px smaller on the 10 s frames of 2026). With that radius
  the frame is taken to show corona where it shows its own Moon, and with its long exposure it takes those pixels
  over. `ael coverage` and `ael stack` say so in a line that starts with `moon:`.
- **Combine the exposure ladder** in linear light, weighting by exposure; a pixel is valid only where at least
  half a frame of real data supports it. Keep a map of valid pixels and one of coverage (frames per pixel).
- **Let every frame come in and go out gradually: its share of the pixel, not only its weight.** Frames never
  agree exactly (sky, transparency, exposure time), so where the stack swaps its frames within a pixel or two it
  keeps a fold that the detail filters draw as a fine line. A ramp of the weight is not enough with a ladder of
  exposures: a long exposure that comes in where only short ones were takes the pixel over at once, however long
  the ramp. Keep the three settings of the template: `"handover": "gradual"`, `"entry": "share"` (with
  `"limb_fade_px": 12`) and `"match_frames": true`. With `"entry": "share"` the stack has data only where every
  frame has it: a ring at the border of the picture, as wide as the frames drifted, is left without data, and
  `ael stack` says how many pixels. Put it in your report. Never pick frames by counting them ("where at least N are
  clean, use only those") and never cut a weight at a distance, a brightness or a frame border. What is under the
  Moon, saturated or without data stays at zero.
- **Check saturation exposure by exposure.** Short frames may retain the inner corona even when the
  displayed image looks white. Inspect the linear HDR and contribution weights before declaring lost data.
  If every exposure clips, mark it as missing; do not reconstruct it.
- Do not trust the camera's as-shot white balance on an eclipse; use daylight or measured ratios, applied in
  linear light. For an astromodified camera, obtain that fact from the owner and measure suitable ratios;
  default daylight/as-shot settings and another camera's coefficients are not a calibration. Check R/G, B/G
  and both green planes. Label a neutral-continuum assumption as provisional, not absolute colour.
- **A low Sun dims the corona unevenly.** The air mass changes across the field: the corona is
  dimmer on the horizon side and brighter towards the zenith, more so far from the Sun. At 4 R☉,
  with k = 0.4 mag per air mass, about ±2 % with the Sun at 30°, ±5 % at 20° and ±23 % at 9° (2026).
  When brightness matters (photometry, comparisons, the radial balance of the image), correct it on
  the linear stack with `ael extinction`: subtract a sky fitted far from the Sun (r ≥ 8 R☉) first,
  use a measured `k` (`ael.extinction.dimming_k`), then rebuild every filter layer. Keep the
  uncorrected stack. The correction changes the brightness across an image the user may already
  have seen: show both full canvases before adopting it. Sky and extinction are degenerate; use
  the correction as a consistency test, not a measurement of `k` (`docs/FIELD_LESSONS.md`).

Output: a 32-bit linear TIFF, the valid map, `geometry.json` (`ael.geometry.EclipseGeometry`) and a receipt.
Show the user a stretched view and look at it yourself at full resolution near the limb before going on.

For a low Sun, `ael extinction --config extinction.json --out new_ext/` sits between `stack`
and `filters` (recipe in `docs/DEVELOP.md`, template in `examples/`; since 1.3.0).

Since 1.2.0 use `ael stack --config stack.json --out new_run/`; the schema and coordinate
conventions are in `docs/DEVELOP.md` and `examples/stack_config_template.json`. Measure
registration and calibration first. Choose `moon_guard_px` from the light your blurred limb takes, measured on two
frames (`ael.stack.limb_loss_profile`), not from the default 2 px: set it where the loss is below 0.5 % and declare
the loss as `stack.limb_loss`, so that `ael coverage` and `ael stack` check it ("The limb margin" in
`docs/DEVELOP.md`). A guard inside the loss leaves a groove that the detail filters draw as a line along the limb. Geometric coverage is distinct from saturation weights.

**Before any filter, read the `frames:` and `seams:` lines that `ael stack` prints** (they are also in
`receipt.json`, under `parameters.frame_mismatch` and `parameters.seams`). The stack measures how much its frames
disagree, follows its own weights and says whether they change frames abruptly anywhere. It prints two verdicts:
`seams:` for everything, and `seams, corona only:` without the limb, the chromosphere, prominences and beads, where
the light really changes from frame to frame and the detail filters do not act. **The corona verdict decides
whether to filter**; the lines that only `seams:` lists are still in the stack, and the user must hear of them.

**First the `moon:` line, if there is one.** It says that the frames were given different Moon radii. Measure one radius on short exposures in reference coordinates. The native
`moon_radius_px` is this radius times the square root of the absolute determinant of the 2 by 2
linear part of `reference_to_input`. Keep each centre. A failing long-exposure line within
10 pixels of the limb needs a radius, saturation and map check before filtering, even if the
corona-only map excludes it. See [the edge guide](../../docs/INNER_CORONA.md).

Then take the **first** row that fits:

| `seams, corona only:` | Do this |
|---|---|
| The line is missing, or says `NOT JUDGED` | It is not a pass. Use the `seams:` verdict in its place and tell the user that the corona was not judged apart. |
| `FAIL` | **Do not filter that stack.** Check the recipe, in this order, change the first thing that is missing and stack again: `"entry": "share"` with `"limb_fade_px": 12`; `"handover": "gradual"`; `"match_frames": true` if the `frames:` line says more than 3 %. If the three are there and it still fails, stop: tell the user where each line is. Do not stack the same recipe again. |
| `WARN` with one line or more | The same three settings, in the same order. If the three are there, go on, tell the user where each line is and look at those places in the strongest filter layer before you deliver. |
| `WARN` with 0 lines | Corona beside the Moon was filled (`"empty_pixels": "fill"`): it is the licence the user chose, not a fault of the weights. Go on, keep the warning in your report and look at the first pixels beside the Moon in each filter layer. |
| `PASS` | Go on. It vouches for the pixels that were judged and the patterns that were tried, no more: after `ael filters`, open `inner_limit_map.png` and check that no corona is coloured as limb, prominence or bead (what is coloured was not judged). |

Whatever the row: the lines that `seams:` lists and the corona verdict does not are on the limb, a prominence or a
bead — tell the user where. One of them within a few pixels of the limb and shown by a long exposure
(`"exposure 10 s"`, `"exposures 1 to 2 s"`) is not a prominence: that exposure is burnt there, or under its own
Moon. Check its `moon_xy` and `moon_radius_px` before you go on. A line far from the Moon and from the border of the picture follows a mask you gave
(a cloud, a defect): open `effective_frames.npy` there and feather that mask. If the `frames:` line still says more than 3 % with `"match_frames": true`, say so: the
check has used that figure, and the receipt names the frames that could not be matched (`parameters.match_frames`).
To compare two recipes, give both the same map of what is not corona (`"inner_limit_core"`). With clouds (two
bands, `band_sigma_px`) `"entry": "share"` and `"match_frames"` are not available: stack without them and tell the
user that the seams of that stack were judged with the old entry.

Never lower `moon_guard_px` below the measured limb loss to gain pixels.

Never cure such a line by moving the threshold that makes it, or by smoothing or masking the filter layer over it:
the line moves and comes back.

**After every change of recipe, judge the change.** Keep the previous linear stack, the previous strongest detail
layer and the previous saved picture, and run on each of the three:

```bash
python -m ael seams --input <new>.npy --against <previous>.npy --geometry stack/geometry.json --reference-arc FROM TO --out <new folder>
#   add --valid stack/valid.npy for the linear stack, and --levels for a layer or a picture in display levels
```

`--reference-arc` is an arc of the limb that the user accepts by eye in the previous version (degrees clockwise
from the top of the image): ask the user for it, do not choose it yourself. A layer or a picture (`--levels`)
without that arc is `NOT JUDGED`. `FAIL`: the change introduced a line; find which step made it by changing one thing at
a time. `NOT JUDGED`: not a pass (if the note says that the arc has no data at some distances, ask the user for an
arc that has, or leave those distances out with `--from-px` / `--reach-px` and say so). If the printed line ends with
`N of them against the threshold of the nearest distance`, the arc had no data at a distance within a pixel of one where
it has: it was judged, say that number with the verdict. Without `--against` the command only lists `CANDIDATES`: beside the limb, real
structure (the chromosphere, a prominence, a star) reads like a seam, so **never cure a candidate before you have
seen it move or vanish with the recipe**. A `WARN` is not a pass: show the place to the user. For the first image
there is no previous version: the two `seams` verdicts of the stack are then the only judge.

**Then list every visible layer that you did not compute again from the new stack** (a finishing layer, a retouch,
a layer from another program). Both versions have it, so the comparison above cannot see what it carries. Compute
it again, or save the picture with that layer on and with it off and run the same command with the first as
`--input` and the second as `--against`, also with `--arc-deg 2 --min-arc-deg 1.5` for short lines. The two
comparisons answer different questions and need not agree: report both, and call the picture clean only if both
say `PASS`. Full guide: `docs/SEAMS.md`.
Hot-pixel detection needs confirmed dithering and uses local-noise-normalised residuals.
With clouds, supply frozen spatial transmission/background maps and use two-band weighting;
never fit just one scalar per frame or share fitted corrections between independent witnesses.

## Step 3 · Open the Photoshop project

As soon as the stack is linear, propose the layered file: it is where the user will spend their time, and every
later step adds layers to it. Use `ael.photoshop` (`pip install -e ".[photoshop]"`): 16 bits, full canvas, one
layer per product. From the bottom up:

1. black background;
2. the linear stack, hidden (the reference: nothing stretched);
3. the display base: the stack stretched for the screen (logarithmic or asinh), visible;
4. the saturated ring and the coverage map, hidden, if there are any;
5. the filter layers (step 4);
6. a lunar source or earthshine candidate when supported, independently aligned in lunar coordinates.
   Keep unvalidated relief hidden and explain its status. Do not omit it silently, paint texture,
   reshape the lunar limb or treat a shared sensor pattern as independent confirmation.

Filter layers are grey and full canvas, with alpha 0 where there is no data. Multiply layers are 0–1 factor
images; Overlay and Difference layers are detail with mid-grey (0.5) as neutral. Before handing the file over,
reopen a uniquely named copy and compare it with what you wrote (`ael.photoshop.verify`). Always write a new file: never overwrite
one the user has worked on, and never save over a file they have open in Photoshop.
Before `app.open`, check all open document paths inside the same script; if the target is open, stop.
Close only the document the script opened, save native exports as copies and restore the previous document.
`ael filters` uses a shared soft highlight shoulder and a separately scaled hidden reference; the original
signed float HDR remains authoritative. Reopening bytes is not the same as checking Photoshop's native render.

## Step 4 · The most useful filters first

Use `ael filters --config filters.json --out new_filters/` (see `docs/DEVELOP.md`).
It offers sixteen portable filter variants; these are not an exact replay of the historical project.
The default selection is the three filters below.

The library has sixteen filter layers. Propose these three first, add them visible at the opacities below, and
leave the decision to the user. These are the opacities of the author's published image, for his data (there the
37 % went to his edge-aware WOW layer and 3 % to his plain WOW): a starting point, not a recipe. Since 1.3.5 the default
WOW is the edge-aware one, as in his image.

| Filter | What it does | Mode, starting opacity | Code |
|---|---|---|---|
| **NRGF** (Morgan, Habbal and Woo 2006) | Evens out the steep fall of brightness with radius, so the whole corona, from the limb to the outer streamers, is visible at once | Multiply, 39 % | `ael.filters.nrgf` (subtract a sky model first: `ael.render.sky_background`) |
| **WOW** (Auchère et al. 2023) | Equalises the contrast of structures of every size: the fine filaments that make the "Druckmüller look". Since 1.3.5 the default is the edge-aware WOW, the author's own operator with range weights taken from a guide: it keeps the lunar limb clean | Overlay, 37 % | `ael.filterbank.make_filter("wow_edge_aware", ...)` (called `"wow_bilateral"` up to 1.3.4). The plain WOW (`"wow"`, the default in 1.3.4) is optional: next to a lunar limb that the data reach it draws rings; to use it further out, blend both layers with a feathered mask. Check fine detail with `ael.gates.fine_detail_fidelity` (issue #4) |
| **ACHF, isotropic** (Druckmüller et al.) | Small-scale detail near the limb | Overlay, 8 % | `ael.filterbank.achf_isotropic`, **on log luminance after subtracting its radial spline, never channel by channel**; since 1.3.4 shown with a level and a spread per ring (`achf_display`), so it does not burn next to the limb when the sky is left in the stack |

Then, if the user wants more: the FNRGF (`fnrgf`, since 1.5.0: an NRGF whose mean and spread follow the angle, so a
bright streamer does not flatten the sector beside it; the author keeps it next to the NRGF on his image), the
extended NRGF (Multiply, 14 %), RHEF (an alternative radial normalisation,
Gilly and Cranmer 2025), local RHEF, MGN (Morgan and Druckmüller 2014), the angular ACHF
(`ael.filters.tangential_highpass`) and WOW bilateral (inspect its fine detail: `ael.gates.fine_detail_fidelity`). Beyond the layered file, `ael` makes structure images,
unrolled polar views and coronal-motion animations (`skills/corona-visualizations/`).

**The inner limit (since 1.5.0).** With the Moon in the geometry, `ael filters` first makes one map of what is not
corona — the lunar limb and its white rim, the chromosphere, prominences, beads — from the colour and brightness of
the data, keeps every filter out of it, takes the hydrogen light out of what the filters read, and checks every
layer against the map. Nothing to add to the recipe. After the run:

1. Read `gates.verdict` in what the command prints. `PASS`: go on. `WARN`: read the warning next to the layer and
   look at that layer where it says. `FAIL`: `gates.failed` names the layer; if it was visible it was written switched
   off; do not switch it on, find the cause (with `failed` empty, the layers do not start at the same place).
   `NOT JUDGED`: no map was made (`inner_limit.why_not` says why; usually the geometry has no Moon).
2. Open `inner_limit_map.png` enlarged and show it to the user: every red or pink pixel must be emission, and no
   corona must be coloured.
3. Never add a margin to the map, never change a threshold to pass a layer, never hide a band along the limb by
   switching scales off near it. The whole of it, with the figures: [`docs/INNER_LIMIT.md`](../../docs/INNER_LIMIT.md).

Rules for every filter:
- read only observed pixels; where there is no data the layer is empty (no fill, no mirror, no continuation);
- the resolution follows the signal-to-noise ratio: smooth where noise dominates;
- the author's display parameters do not transfer to other data: derive the ranges from the user's image
  (percentiles, robust scale per ring) and write them in the receipt.

For the runnable command, use `ael.filterbank`: isotropic high-pass subtracts a smooth
spline of ln luminance versus ln radius before filtering, and Multiply layers use the
same limb ramp as the base. Do not subtract a staircase of ring medians. The `nrgf_log`
variant replaces historical inward extrapolation with a measured-data log variant.

For historical comparisons only, the research operators (`v86_operadors.py`, `wow_v95.py`, `f3_filtres_v97.py`) read the canvas geometry of the
author's image from module constants (`CX`, `CY`, `RS`, `H`, `W` in `v86_comu.py` / `v97_comu.py`) and his own
files: provide a small module with the user's geometry before importing them, follow the recipe, and say so.

## After the first image

If the user brings a preferred existing edit, clarify whether they want detail
recomputed on that edit or each existing filter aligned with the reference base.
Preserve the manual source and use separate controls for the latter. A fitted Moon
disk does not prove coronal registration; a filter's alpha boundary is not a measured
lunar limb. See the [existing-edit case study](../../docs/EXISTING_EDIT_CASE_STUDY.md)
for held-out failures and native-save checks. Its zero-opacity starting point is
optional for preserving an existing look, not a replacement for the defaults above.
The rest of that contribution (variable framing without calibration frames, rings,
earthshine, Photoshop, validation), what the package was checked for, and two filter
limitations found while checking it are in the
[field lessons](../../docs/FIELD_LESSONS.md#a-field-case-contributed-by-nlfotografia-issue-1).

Show the result, then let the user lead the aesthetics (opacities, combinations, curves). When they point at a
defect — a ring, a seam, a stain at the limb — go to `skills/corregeix-artefactes/` and cure it where it is born.
A fine line parallel to the limb that comes back after every cure is a seam of the stack until shown otherwise:
`docs/SEAMS.md`. A layer made on an older stack carries the old lines: regenerate it, or measure the picture with
that layer on and off.

When they publish, suggest (never impose) the courtesy credit line in `AGENTS.md`.

## Field checks

Read `docs/FIELD_LESSONS.md` before diagnosing white inner corona, radial grooves or dust.
Measure rings at the input and at the operator output: NRGF statistics and RHEF quantiles are now
evaluated continuously in radius. Never remove an operator artefact by blurring the final layer.
After changing a calibration, regenerate the stack, display and every dependent filter.
Preserve prior user work and compare full canvases before changing an existing image's presentation.
To check the result against K-Cor, SOHO/LASCO or SDO/AIA, follow `skills/coronagraph-comparison/`.

## Invite a contribution when there is a lesson to share

After a useful stage, identify any reusable lesson: a camera-specific measurement, an unclear instruction,
a bug, a failed approach or a validation limit. If there is one, prepare a short local draft using
[CONTRIBUTING.md](../../CONTRIBUTING.md), then invite the user to share it in their language. Explain the concrete
benefit to the next photographer, show the exact public content and destination, and get explicit permission
before submitting. Keep the user's chosen attribution and private material under their control.

Offer once per finding at a natural stopping point. If the user declines, continue helping without pressure.
No new finding means no invitation is needed. Report separately whether the contribution is a local draft,
a submitted issue or pull request, or accepted by PeterWar; only PeterWar can incorporate it into `main`.
