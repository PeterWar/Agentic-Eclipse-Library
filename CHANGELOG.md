# Changelog

## 1.7.0 — 25 December 2026

**The colour of ordinary eclipse photographs follows the iron that satellites see at about 2 and about 1 million degrees**
([`docs/COLOUR.md`](docs/COLOUR.md)). Checked with 33 cameras at the eclipses of 2017, 2024 and 2026 against SDO/AIA and
GOES/SUVI (in 2026 only the hot iron was seen); 31 of the cameras belong to volunteers of the Eclipse Megamovie projects.
Figures, failures and limits: [`docs/VALIDATION_1.7.0.md`](docs/VALIDATION_1.7.0.md).

- New module `ael.colour` and command `ael colour`: linear RGB stacks of one or more cameras, or measurements shared by
  others, become maps of hot and cool iron with a verdict (`PASS`, `CANDIDATE`, `NOT SEEN`, `NOT JUDGED`). White light
  decides which cameras enter, and finds a wrong north or a mirror image. The controls are every rotation and mirror of the
  satellite image, the same channel at another eclipse, half of the cameras against the other half, each half alone against
  the satellite, the red without the green for the cool iron, and false colours made of the brightness alone. Template: `examples/colour_config_template.json`.
- `ael.colour.channel_shift`: how far the red and the blue image of a stack lie from the green one, in pixels.
  `ael.colour.inject`: a known signal in a copy of the stack, to know whether a processing chain keeps it.
  `ael.colour.solar_p_angle_deg`: the solar north for a time, without any other package.
- `ael.colour.save_measurement` and `load_measurement`, and `"share": true` in the recipe: a file of about 4.5 MB per
  camera, with the unrolled corona and only what the user writes in it, to add cameras of several people. A form for GitHub
  issues to share it.
- Skill `corona-colour` (English), also in the Codex and Claude plugins.
- Rule 14 of `AGENTS.md`: two results that agree can share the same mistake.
- Fifteen tests with known truth (`ael/_tests/test_colour.py`).
- `docs/images/` holds the figures of the guide and one photograph of the author. The MIT licence does not cover the photograph
  or the two figures made from photographs of 2024 (CC BY-SA 4.0): [`docs/images/README.md`](docs/images/README.md).
- The release has the measurements of the 21 cameras of 2017 (CC0 1.0), to repeat those rows and to add a camera to them.
- Three research notes lose links to private conversations, and `docs/DEVELOP.md` says how a flip changes the Bayer pattern
  of a stored FITS (after issue #12).
- Stacks, filters, gates and connectors do not change. The connectors' packages carry the new engine.

## 1.6.1 — 12 December 2026

- Stacks with `"entry": "share"` and `"edges": "common"`, the settings of both RAW connectors: each colour plane uses the
  fraction of the interpolation support that is valid, so that a partially sampled sensor edge no longer changes the share
  of a long exposure abruptly. Pixels with full coverage keep the same values. Noise can still vary at the edge
  ([`docs/SEAMS.md`](docs/SEAMS.md#shared-sensor-edges-in-161)).
- A failed corona check says where its peak is, in pixels, and how far from the nearest edge of the image; a stop of the
  filters gives separate counts of warnings and failures.
- Photoshop connector on Windows: the native mask of the RAW picker and a supervised Python worker. Native Windows
  testing is pending.

## 1.6.0 — 12 December 2026

Both RAW connectors use the new stack settings and enforce the measured inner limit. See
[the diagnostic guide](docs/INNER_CORONA.md) for missing data, common coverage, the
experimental coverage-weighted NRGF and the limits of the tests. Frame matching now
compares identical pixels. The common field follows the interpolation support of every
sensor plane, including during optional recovery beside the base Moon. The plain WOW
and both rotational gradients use a centred logarithm.

**Seams: the stack says where its weights would draw a line, and a command says which lines a change introduced.**
A stack is a mean of frames that never agree exactly. Where the share of each frame in a pixel changes within a
pixel or two, the stack keeps a fold of a few tenths of a percent, invisible in the linear data, that the detail
filters draw as a fine line. On the 2026 image such a line came back in eight versions, each time where the rule
of the day changed which frames made the pixel; what removed it was a recipe without thresholds
([`docs/SEAMS.md`](docs/SEAMS.md)).

- **Three settings of the stack for a ladder of exposures on real frames: each frame comes in by its share, the
  frames are matched to one another, and the corona gets a verdict of its own.** A ramp on the weight of a frame
  does not make its share continuous. With exposures from 1/3200 to 1/8 s that do not burn beside the limb, a
  long frame that comes in where only short ones were takes the pixel over within a fraction of a pixel, however
  long the ramp: on 67 frames of the totality of 2026 the fold that the weights predict 6.4 px from the limb, for
  frames 2 % apart, was 1.29, 1.17 and 1.15 % with ramps of 4, 12 and 24 px. The template and RAW connectors select them explicitly:
  - `stack.entry: "share"`: where some frame is coming in beside its own limb, the share of each frame is
    decided once all are known (`ael.stack.entry_shares`): each level of entry is split among the frames that
    have reached it, in proportion to their weights. A frame also steps back from its own burnt pixels along
    `limb_fade_px`, in space. Where all the frames come in together the weights are unchanged. At the edges of
    the sensors, which end elsewhere in every frame when the mount drifts, all the frames end together
    (`stack.edges: "common"`, the default with `"share"`): the stack has data only where every frame has it, and
    a ring as wide as the drift is left without data (1.4 % of the canvas on those frames). `"own"` keeps the
    ring: every frame comes in from its own edges by its own ramp (`ael.stack.edge_levels`), and two corners keep
    a short line.
  - `stack.match_frames: true`: a first pass measures every frame against the stack of all, in cells of 16 px,
    and the stack is made with each frame divided by that ratio smoothed over 48 px (`ael.stack.frame_fields`).
    A frame too faint for that gets one scale; one that cannot be measured at all is left as it is, and the
    receipt names each. Twice the time. A matched stack is not for measuring the sky or the outer corona.
  - The stack **measures** how much its frames disagree (`parameters.frame_mismatch`) and the check uses that
    figure, never less than the 2 % assumed; and it prints a second verdict, `seams, corona only:`, without what
    the inner limit finds not to be corona (`parameters.seams.corona`, gate `no_seam_in_the_corona`;
    `stack.inner_limit_core` gives a fixed map). The corona verdict is the one that decides whether to filter;
    the lines that only the first verdict lists are told to the user.
  - **The Moon has one size.** `ael stack` and `ael coverage` say `moon: WARN` when the frames are given Moon
    radii more than 1 px apart (`parameters.moon_radius`, gate `one_moon_radius`), and no seams verdict of such a
    stack is a pass. A fit of the limb on a long exposure finds a smaller disc, because the inner corona spills
    over it (443 px on frames of 10 s where the bursts give 453); with that radius the frame is taken to show
    corona where it shows its own Moon.

  On those 67 frames, with one map of what is not corona and what the frames were measured to disagree by: by
  weight, 6.3 % and 32 lines in the corona (FAIL); by shares, 6.3 % and 29 fainter ones (WARN); by shares with
  the frames matched, 1.2 % and none. The last is still a WARN, because corona beside the Moon was filled there
  and the border of a fill is not followed. The grain rises 8 to 18 % between 5 and 18 px from the limb. The
  recipe by weight is the one that a smaller model, shut in with the library and the RAW files, had reached by
  following the guide: six stacks, `seams: FAIL` on the six ([`docs/SEAMS.md`](docs/SEAMS.md), "What was
  measured"). A second run of the same model, with the three settings, is what showed the borders of the picture
  and the size of the Moon: its stack had 6 lines along the four borders and failing lines 4 px from the limb;
  with the edges in common and one radius, none in the corona. A third run, with the library as it is, left no
  line in the corona (one model, one eclipse: an indication). The template, the first-steps skill and the guide
  give `"entry": "share"`, `"limb_fade_px": 12` and `"match_frames": true`. Neither works with two bands
  (`band_sigma_px`), and both RAW connectors use the three settings. Five tests more (`ael/_tests/test_seams.py`):
  the shares, the second verdict, a totality with bursts, a drifting sensor, a bright spot and frames 6 % apart,
  judged against the scene that made it, a long exposure that ends a few pixels behind a burst, and frames with
  two Moon radii.
- `ael stack` follows its own weights (`ael.seams.Provenance`): with the very weights of the stack it stacks a
  label per frame (time, each exposure against the others, two random ones) and judges the fold of the result
  across 1 px. It prints `seams: PASS | WARN | FAIL | NOT JUDGED` with the lines found, where they are and what to
  change, returns it under `seams`, and writes it to the receipt (`parameters.seams`, gate
  `no_seam_from_the_weights`) with `effective_frames.npy` and `seams.png`. A line shows from 0.3 % of the light
  (FAIL) and the warning is from 0.1 %; a change of the number of frames by half between neighbouring pixels also
  warns. The stack is written in every case. New keys `stack.seams` (default `true`) and `stack.frame_mismatch`
  (default 0.02). No pixel of the stack changes.
- `ael seams --input … --against … --geometry …` judges what a change did along the lunar limb, on a linear
  stack, a filter layer or a saved picture, all around the Moon and from 3 px outside it
  (`ael.seams.limb_folds`): FAIL or WARN on the lines that the change introduced, and a list of the ones it
  removed. Without `--against` it only lists `CANDIDATES`: on a real image the chromosphere, the prominences and
  the stars read like a seam or far more (130 candidates on the cured 2026 stack). With `--reference-arc` the
  thresholds come from an arc that the user accepts by eye; `--exclude-arc` and `--protect` leave out what is not
  corona; `--arc-deg` and `--min-arc-deg` set how long a line must be. Exit code 0, 1 (FAIL) or 2 (NOT JUDGED:
  nothing was measured, which is not a pass). On the 2026 image the old stack judged against the cured one fails at
  three of the places marked by eye and nowhere else; a finishing layer made on the older stack, judged on against
  off, shows lines at the two places marked by eye in the version that still had it (one of them only with arcs
  of 2°) and, with arcs of 2°, one more about 4° away that had not been marked.
- `ael.seams.share_turnover`: an upper bound of the fold for any per-frame errors, in any direction, when every
  weight map can be kept.
- **Found with it:** the default `"handover": "exposure"` makes a line along the isophote where an exposure nears
  saturation (WARN, 0.24 % for frames 2 % apart, on a synthetic ladder of five exposures; injected into the 2026
  stack, twice what the strongest filter shows on the side nobody marked). `"gradual"` removes it (0.08 %). The
  default is **not** changed in this version; `examples/stack_config_template.json` now sets `"gradual"`, which
  both connectors already used. In that ladder the limb ramp (`moon_guard_px` 2, `limb_fade_px` 4) makes no such
  line; with exposures that do not burn beside the limb it does, and `"entry": "share"` is for that.
- Limits, stated in the guide: the check sees per-frame brightness errors in the patterns it tries, not errors
  that vary inside a frame, nor anything done after the stack (a fusion of two telescopes, a mask, a layer made on
  an older stack). The thresholds come from one image. The connectors show the verdict and keep it in the receipt.
- Rule 13 of `AGENTS.md`, a step in `skills/eclipse-first-steps/` and a section of `docs/FIELD_LESSONS.md`. Ten
  tests with known truth (`ael/_tests/test_seams.py`).
- The guide was read by a smaller model with nothing but the library, one run for each of two cases (a stack from
  zero with the default handover; a picture with a layer kept from the older stack): it did what the guide asks
  in both. What it found unclear is now stated: where the reference arc comes from, that `--levels` has no fixed
  levels, what `worst` and `removed` list, that the two comparisons answer different questions, the exit code of
  `ael stack` and the axes of `limb_folds.png`. `ael seams` prints the judged fraction with one decimal.
- A second reader with the code got three defects through, and they are closed. A bright line turned into a dark
  one of the same strength was listed as removed: it is now a line introduced (`sign_flip`). A line at a distance
  where the reference arc had no data had no threshold, and its samples were still counted as judged: only samples
  that have a threshold are counted now. Such a distance within 1 px of one that has a reference is judged against
  that nearest threshold (real data does this where the arc starts a fraction of a pixel farther out than the rest
  of the limb) and its samples are reported in `samples_on_borrowed_threshold`; farther than that the result is
  NOT JUDGED. And `share_turnover`, which the text called
  exact, read zero where the shares bend only along the diagonals: it is now an upper bound in every direction.
  One test for the three. The length of a line is the diagonal of the box that holds it: the guide says so.

**The base instant: the stack asks which Moon the picture shows, and says what that choice leaves without data.**
During totality the Moon crosses the Sun (28.5 px in 105 s on a 2026 train), so a picture shows the Moon of one
instant, with its prominences and beads; the corona comes from every frame, each outside its own Moon. On the side
the Moon is moving towards, the corona beside that Moon is shown only by the frames taken before the Moon got there.
With the Moon of second contact there are none, and a band along half the limb is left that no frame shows clear of
its own limb. Found on the 2026 image: the picture drew the Moon of second contact, the chain took as its limb the
one of four seconds later, and whatever filled the gap between them came back in every version as a line beside the
limb.

- `ael stack` needs `stack.base_instant` (`"first"`, `"middle"`, `"last"`, a frame, a place along the Moon's
  path or a Moon). Without it nothing is stacked and the message tells the agent to **ask the user**. The Moon of
  the base instant goes to `geometry.json`. Recipes written for 1.5.0 stop with that message: add the key.
- `stack.empty_pixels`: `"stop"` (default) stops when corona beside the base Moon is within the guard of the limb
  in every frame, and says how many pixels, where, which base instant leaves the fewest, and the two other ways
  out; `"keep"` leaves them without data, as 1.5.0 did (`empty.npy`); `"fill"` takes there the corona of the frames
  that show those pixels beside their own limb (`limb_fill.npy`): observed light, blurred by the limb, declared.
  What every frame has under its Moon cannot be filled and is counted apart. The filled pixels keep the loss of
  light of the limb (a quarter at 1 px): `docs/DEVELOP.md` says what a filter does with it and what dividing it
  out takes (each frame's limb with the lunar relief, per colour), as measured on the 2026 train.
- `ael coverage --config stack.json` prints the table of base instants from the geometry alone (no pixel is read).
  On the 67 frames of the 2026 train, with a guard of 2 px: the first instant leaves 2 865 px (a band 2 px wide
  along half the limb), the middle 199 px (two arcs of 20 degrees where the limb slides sideways).
- **Both connectors take the middle of the Moon's path over the chosen frames as the base instant** and do not ask.
  Their lunar disc is now that Moon; until now it was a disc that covered every position of the Moon (wider by
  half its motion), and the filters left out the whole band the Moon swept. Not yet run on real photos inside
  Photoshop or PixInsight.
- Tests: `ael/_tests/test_base_instant.py` (four cases with known truth).

**The limb margin: the stack can check `moon_guard_px` against the light the blurred limb takes.** Each frame enters
the stack from `moon_guard_px` of its own limb as it is: the light that its blurred limb takes from the corona beside
it is not divided out. On one telescope, measured with its own frames (blur sigma about 1.45 px), the limb took 9 %
at 2 px, 3 % at 3 px and 1 % at 4 px. Where several frames have their limb at nearly the same place, their losses
add up into a groove, and a detail filter draws it as a line parallel to the limb.

- `docs/DEVELOP.md`, "The limb margin": what happens, how to choose the guard (where the measured loss is below
  0.5 %) or what dividing it out takes, and how to measure the loss with two frames of the same exposure.
- `stack.limb_loss` (optional): `{"measured": [[distance_px, fraction lost], ...]}` or `{"psf_sigma_px": s}`.
  With it, `ael coverage` and `ael stack` report `limb_margin` (the loss at the guard and the smallest guard where
  it is below 0.5 %) and warn when the guard is smaller; the receipt has the gate
  `moon_guard_beyond_declared_limb_loss`. It changes no pixel, and no default changes.
- `ael.stack.limb_loss_profile`: the loss measured from two frames stacked alone onto one canvas, where the Moon has
  moved between them.
- Tests: two cases with known truth in `ael/_tests/test_base_instant.py`. Five frames blurred by a Gaussian of
  sigma 1.45 px, with their limbs within 1 px of each other, leave a groove of about 10 % with a 2 px guard and
  0.5 % with the recommended 3.8 px. Two frames 16 px apart measure that loss to within one point from 2 px out.

**Both connectors: a short exposure is no longer left out because its light "does not follow the other frames".**
Found with twelve photos of one exposure ladder of 2026 under a clear sky (1/2000 s to 1 s): the 1/1000 s photo was
left out with *gain 1.17, scatter 22 %*. The light of each photo is measured on a grid of cells around the Sun, and
the noise floor was asked of each pixel before taking the cell's median. Where a short exposure's corona is near the
floor, only the pixels that the noise lifted above it were kept, and their median read up to a third too bright (a
cell with a true median of 20 DN read 37 DN). The floor is now asked of the cell's median (`photometry_grid` in
`python/ael_auto.py`). On those photos the measured gains of the two shortest exposures go from 1.46 and 1.17 to
0.99 and 0.98, and all twelve are stacked. Not yet run again on the other sets of the validation.

**Both connectors: a run that keeps a single photo ends with a result, not with `Error: 'files'`.** Reported by a
user: twelve photos of the 2024 totality taken through cloud. The cloud's own texture changes from one photo to the
next, the corona's does not show through it, and eleven photos could not be registered on the corona. The engine
(`python/ael_auto.py`) then stopped while it measured the light of the one photo left, with a message that named
nothing: the level fields need two photos, and the stack asked for them all the same. It now makes the image from the
photo it kept, and the closing message lists every photo left out with its reason, as in any other run. A single
photo is not a stack: its noise and its saturated inner corona are those of that photo.

**PixInsight connector: a Python is found on Windows.** Reported by a user on Windows: with Python installed, the
connector answered *No Python 3.10 or later with AEL's dependencies was found*. On Windows
it tried one candidate of its own, the bare name `python`, and refused it before starting it, because a bare name is
not a file; every other place it looked in was a folder of macOS or Linux (`bin/python`). Its message also advised
`python3 -m pip install …`, which on Windows is often the Microsoft Store's invitation to install Python. Not yet run
on a Windows computer: what follows was checked on macOS, on a made-up Windows disk
(`plugins/pixinsight-ael/tests/windows_search.py`, 26 checks).

- **The search on Windows** (`aelBridgeWindowsPythons`): the Pythons of the `py` launcher (its default first, where
  `py -m pip install` puts the packages), `python.exe` in the folders of `PATH`, the folders of the python.org
  installers (newest version first), conda, the virtual environments of the home folder (`Scripts\python.exe`) and,
  last, the Microsoft Store's aliases. Only what is there is tried.
  `AEL_PYTHON` may be written as Windows writes a path, with `\` and with quotes; a Python that is chosen, saved or
  named there and serves is used without looking further.
- **The environment of the Python on Windows.** A process started from PixInsight gets only the variables it is
  handed. The Python now gets the user's folders (`APPDATA`, `LOCALAPPDATA`, `USERPROFILE`, `TEMP` …), without which
  it does not find packages that `pip` installed for the user alone, and `PYTHONUTF8=1`, so that paths with accents are
  read as PixInsight writes them.
- **Paths in the answers.** Python on Windows answers with `C:\…`; the connector turns them to `/` before it opens a
  result, since PixInsight's functions take a path apart at `/`.
- **The message on Windows** says `py -m pip install --upgrade …` in the Command Prompt, names `rawpy` and
  `exifread`, asks to restart PixInsight, and lists the Pythons that were tried with the reason for each, or says that none was found.
- **Progress note** (`python/ael_auto.py`, both connectors): on Windows a file cannot be replaced while another
  program reads it, and the connector reads the progress note twice a second. The engine now waits for it and, if it
  is still busy, skips that note, so a busy note does not stop the run. This applies on every system; it has no
  effect on the images.

On macOS and Linux the search, the environment and the message are the ones of 1.5.0. Not covered: the Python
packaged by the Microsoft Store (it keeps what it writes to the temporary folder in a private copy), and the
dependencies of each operation (the probe checks that AEL imports, not `rawpy`).

## 1.5.0 — 2026-11-17

The filter layers get an inner limit, and four of them draw weaker bands along the edges of the data (between a half
and a ninth for three of them and for the local part of the MGN, on one image; the `mgn` layer with its global term,
by about a third); both WOW layers still draw them. Everything was found on the author's image of the
12 August 2026 eclipse, where he judged each step by eye, layer by layer; this version carries the method into the
library, behind one command. The Codex plugin goes to 1.1.7; the
Claude Code plugin of this repository's marketplace and the Claude plugin folder go to 1.5.0. Method, how to read the
verdict, figures and limits: [`docs/INNER_LIMIT.md`](docs/INNER_LIMIT.md); what was checked:
[`docs/VALIDATION_1.5.0.md`](docs/VALIDATION_1.5.0.md).

**The inner limit**

- **`ael.zones.inner_zones`**: one map, to the pixel, of what is not corona — the lunar limb and its white rim, the
  chromosphere, prominences and Baily's beads — from the colour and the brightness of the data. No margin, no
  feather, and pockets of corona inside a prominence arch stay corona. The pixels where the light that is not corona
  is 5 % or more are the core; no filter acts there or sees it.
- **A filter input without the hydrogen light**: around a prominence, where the pixel is still mostly corona, red and
  blue are clipped to the corona's colour and green takes a small measured correction. The display base is not touched.
- **`ael filters` uses both by default** when the geometry holds the Moon, writes the map as a picture
  (`inner_limit_map.png`), makes an Overlay layer transparent in the core and carries only the level of a Multiply
  layer through it, and checks every layer with the inner-limit gate: a layer that fails is written switched off.
  The command returns `gates.verdict` (`PASS`, `WARN`, `FAIL`, `NOT JUDGED`). New optional recipe keys: `inner_limit`
  (`"auto"`, `true`, `false`), `edges` (`"unbiased"`, `"classic"`), `gates` (`"enforce"`, `"report"`).
  `"inner_limit": false` with `"edges": "classic"` gives the layers of 1.4.2, except the NRGF (`nrgf`, `nrgf_log`), whose chain over cut annuli is anchored on the whole ones with either value, a correction to the chain of 1.4.2
  (see "Also in this version").

**Operators that lean less on an edge** (`make_filter(..., edges="unbiased")`, the default; `"classic"`: the operators of 1.4.2)

- `ael.filters.local_fit`: the mean a whole kernel would see of the polynomial fitted to the observed pixels; the
  plain mean where the kernel is whole. Used, at order 2, by the MGN (`mgn(order=2)`), the isotropic ACHF and the
  Hessian layer (`normalized_gaussian_fit`).
- The chain over cut annuli, already in the NRGF, now also in the radial profile subtracted before the isotropic
  filters (`radial_log_residual(partial_annuli="chain")`) and in the local RHEF
  (`radial_quantile_rank(partial_windows="chain")`, for the windows the Moon cuts).
- **`fnrgf`**, a new layer outside the defaults and outside `"all"`: the Fourier normalising-radial-graded filter of
  Druckmüllerová, Morgan & Habbal (2011), with the annuli the Moon cuts measured in chain (`ael.filters.fnrgf`).
- On a crop of the 2026 image, false hole grown by 80 px, 3–6 px from the edge, in spreads of each layer: the local
  part of the MGN (`mgn(h=0)`) 2.09 → 0.23, isotropic ACHF 3.01 → 0.58, Hessian 3.75 → 0.75, local RHEF 30°
  0.88 → 0.42 and 60° 0.61 → 0.28. The `mgn` layer with its global term reads 5.4 → 3.4: that term follows the
  extremes of the observed data, and a larger hole changes them.
- **Not cured:** both WOW layers. The edge-aware WOW (the default) got worse with each of three attempts. For the
  plain WOW, a dense-kernel starlet without the fade of the coarse scales (`starlet(kernel="dense")`; the residual of
  `radial_log_residual(partial_annuli="chain")` through `wow_measured(starlet_kernel="dense", edge_completeness=None)`)
  is what the author's image now uses, and it is an
  option only: it improves the false hole on his image (0.86 → 0.33) and draws a level along the edge on synthetic
  scenes with the truth known (three times the error of the 1.3.4 WOW). Issues #3 and #4 stay open.

**Gates** (`ael.gates`), each with its negative control in the selftest

- `inner_limit` (and `inner_limit_selfcheck`): every layer starts where the map says, like the others, with nothing
  inside the core.
- `false_hole`, `false_hole_regression`: what an operator does next to an edge, with the truth known — pretend the
  hole is larger and run the operator twice.
- `gramophone`: fine concentric rings a step adds to a layer, against the plain layer as control.
- `zones_against_truth` on `ael.synthetic.inner_scene`: a map against a colour scene whose truth is known (an arch
  with a pocket of corona inside, a white rim, beads). It is the only gate that sees a core that is too large.

**Also in this version**, found while rebuilding the author's 2026 image from the raw frames

- **NRGF over cut annuli** (`partial_annuli='chain'`, the filter bank's NRGF since 1.4.1). The chain summed its terms
  from the first annulus of a run. With the Moon off the Sun's centre and data up to the limb, the first annuli are
  the cut ones, and what the bridging added there was carried to every whole annulus beyond: on the author's 2026
  canvas the profile drifted until the layer read −18 spreads from 1.5 R☉ outwards. The sum now counts from the
  nearest whole annulus (`ael.radial._anchored_chain`); whole annuli give exactly the `'observed'` result.
- **Extinction with a plate fitted on stars**: `airmass_map_from_site(offsets='true')` takes each pixel to its true
  direction and refracts it point by point. Image vectors from a star plate, passed as apparent offsets, were wrong
  by up to 0.027 in air mass at the corners of the 2026 canvas with the Sun at 9° (1 % in the extinction factor).
- **A uniform background**: `correct_extinction(pedestal=…)` adds a constant level back instead of the sky map.
- **The operator and the display of a layer as two steps**: `filter_detail` returns a layer before its display
  mapping and `frozen_display` measures one display curve and keeps it, so that layers that must be compared share
  one yardstick (a yardstick measured ring by ring on a noisy layer and applied to a clean one prints fine
  concentric rings).
- **A noise floor for the edge-aware WOW**: `wow_edge_aware(noise_floor=…)`, off by default. A floor in the divisor
  lowers detail and noise alike; it is not a noise reduction.
- **Smoother quantiles for the RHEF**: `radial_quantile_rank(smooth_bins=…)`, off by default.

**Documentation and skills**

- `AGENTS.md`, rule 12: filters act on the corona, and only on it. `skills/eclipse-first-steps/` reads the verdict of
  `ael filters` in three steps. `docs/FIELD_LESSONS.md`: what the inner limit taught.
- From Eduardo Piñas's field report (issue #12): a file another program already demosaiced can still hold the raw
  mosaic, and should then be stacked as `bayer`; the first frame of each video sequence of an exposure ramp can
  carry the previous exposure (`docs/DEVELOP.md`, `docs/FIELD_LESSONS.md`, `skills/eclipse-first-steps/`).

**Connectors.** The PixInsight and Photoshop connectors keep the operators of 1.4.2: their engine asks the library
for `inner_limit: false` and `edges: "classic"`. One of their three default layers changes, the NRGF, by its
corrected chain: on six frames of the 2026 eclipse, 0.2 % of the display range in the median and 1 % at most; the
linear master and the other two layers are the same pixel for pixel. The inner limit has not been run inside
PixInsight or Photoshop. Their scripts and dialogs do not change.

**Limits.** One image: the map, its two thresholds and the limits of the gates were set on the 2026 data, at 440 px
per solar radius. No second real image has been through `inner_zones`. A mono camera has no prominences in the map.
`ael structure` does not use the map. With `edges="unbiased"` the layers above change within some tens of pixels of
an edge of the data: compare full canvases before adopting them for an image that already exists.

What the rebuild of the 2026 image also showed, and the engine does not solve: the general-purpose layers of
`make_filter` are not the layers of the author's published image.

Earlier, on 7 November, without a version of its own: the Claude plugin folder `plugins/claude-ael/` stopped carrying
the engine. Claude's plugin directory accepts programs only from organizations it has verified; from anyone else it
takes Markdown, text, JSON, YAML and images. The folder keeps the seven skills, the documentation, the recipe
templates and the images; its setup guide, [`plugins/claude-ael/docs/USAGE.md`](plugins/claude-ael/docs/USAGE.md),
installs AEL from the wheel of its GitHub release once the user approves it, and pip checks the wheel against its
SHA-256 fingerprint. `tools/build_claude_plugin.py --check` also lists every file of a type the directory refuses.

## 1.4.2 — 2026-11-02

Three filters that the author tried as hidden test layers on his 2026 image join the library, outside the defaults:
NAFE, the SWAP filter and the Larson–Sekanina rotational gradient. A recipe lists them by name; `"all"`, the defaults
and the connectors do not change. The Codex plugin goes to 1.1.6; the Claude Code plugin of this repository's
marketplace and the Claude plugin folder `plugins/claude-ael/` go to 1.4.2. What each filter does, what was checked
and its limits: [`docs/NAFE_SWAP_LARSON_SEKANINA.md`](docs/NAFE_SWAP_LARSON_SEKANINA.md); measurements on the 2026
stacks: [`docs/VALIDATION_1.4.2.md`](docs/VALIDATION_1.4.2.md).

- **`nafe`** (`ael.filters.nafe`; layer `09 NAFE`, Overlay, starting opacity 0.79): the equalized image E of the noise
  adaptive fuzzy equalization of Druckmüller (2013, ApJS 207, 25, eq. 11–14 with eq. 13 as printed), written from the
  paper. The gate σ is 12 times the pixel noise measured beyond 4 R☉; `make_filter('nafe', ..., nafe_sigma=...)` takes
  another. In Overlay the opacity plays a role like the paper's weight w, but 79 % in Overlay is not w = 0.79: it is
  the opacity of the author's test layer, where NAFE adds at 1.3–3 R☉ the contrast his edge-aware WOW adds at 37 %.
  On the author's 2026 base, with his σ of 12 DN given by hand, it gives his test layer within 7.9e-5 rms (correlation
  0.999998); with the σ it measures by default, 12.49 DN, rms 0.0017, the figures of the day it was written.
- **`swap`** (`ael.filters.swap_filter`; layer `16 SWAP filter`, Normal): the filter of Seaton, Berghmans, Bloomfield
  et al. (2023, Solar Physics 298, 92), its part above the limb: the image divided by F′ = (F + t0)^0.75 (eq. 1 and 2),
  with F a running median along each circle over ±15° blurred by a Gaussian of σ = 4 px, and t0 the median of F as
  the paper advises; shown as its fourth root from 0.5 to 2.0 (eq. 2), after dividing by its median. On the 2026 stack
  its filtered image agrees with the September research recipe, run again on the same input, within 1.7e-5 for 99 % of
  the pixels (at most 1.2 %), with the same t0.
- **`larson_sekanina_1`, `larson_sekanina_0.4`** (`ael.filters.larson_sekanina`; layers `15a`/`15b`, Overlay, 0.20):
  the rotational gradient of Larson & Sekanina (1984, AJ 89, 571) around the Sun on ln L, smoothed as the
  signal-to-noise ratio falls, with Δθ = 1° and 0.4°. A ray narrower than Δθ comes out with two dark copies at ±Δθ;
  compact bright objects give saturated copies, so the band of 0.035 R☉ next to the Moon always leaves the input and,
  in a recipe, so do the prominences, found by their colour (`ael.filterbank.red_excess_mask`; not with a mono input).
  On the 2026 stack the prominences it finds are those of the author's research layers, pixel for pixel, and the layers
  agree with those layers made again with their own script (correlation 0.99975; rms 0.00099 for 1° and 0.00094 for
  0.4° in layer units, 0.0087 and 0.0085 next to the limb).
- **Keys' kernel with a = −0.5 for the turned values.** The Larson–Sekanina layers read ℓ(r, θ ± Δθ) with Keys' cubic
  convolution with a = −0.5, exact for a quadratic. OpenCV's cubic interpolation, which the research layers used, has
  a = −0.75, not exact even for a straight gradient: on a synthetic corona with no angular structure, where the
  gradient should be zero, it left a fixed pattern of up to 4.5e-4 in ln L at 1.1–1.6 R☉ (6e-6 with a = −0.5).
- **`ael.filterbank.EXTRA` now holds every layer outside `"all"`**: the five structure layers of 1.4.1, now also named
  `ael.filterbank.STRUCTURE`, and the four new ones. Code that passed any name of `EXTRA` to `structure_filter` must
  pass a name of `STRUCTURE` (or call `make_filter`).
- **Third-party GPLv3 code removed from `3-RECERCA/tools/`**: a copy of Eric Buchlin's NAFE implementation
  (`aia-movie`, GPLv3) that a September research layer used, the script that called it and a C++ translation of it in
  `v31_purs/`, and eleven more copies of that implementation in the folders of the next test versions
  (`v32_arcs_20260907` to `v42_20260910`, `purs/sources/`). They lacked the GPLv3 notice in this MIT repository.
  Earlier versions of the repository and its Git history still contain them. The receipts stay, with a note that
  credits the method to Miloslav Druckmüller (`3-RECERCA/tools/v31_purs/LLEGEIX-ME_NAFE.md`). The library's `nafe`
  uses none of that code; that research layer blended 0.8 of E with 0.2 of a gamma image and is not this filter.
- Tests: 13 new (`ael/_tests/test_nafe_swap_larson.py`), with their controls; selftest 137 of 137 in the source tree
  and in the wheel. The connectors' code does not change, and their engine gives the same linear master and default
  layers as 1.4.1, pixel for pixel.

## 1.4.1 — 2026-10-31

After their author first used the PixInsight connector on photos of other cameras and eclipses (a Sony A7S behind a
Questar, under thin cloud, 2024; a Canon EOS 6D, 2024), three artefacts are cured where they are born, in the engine
both connectors share; the dialogs ask for less guesswork, and Photoshop shows AEL's progress in its own window. The Codex
plugin goes to 1.1.5; the Claude Code plugin of this repository's marketplace and the Claude plugin folder
`plugins/claude-ael/` go to 1.4.1.

- **Exposure boundaries under thin cloud** (`python/ael_auto.py`, both connectors). With thin clouds or haze one gain
  per frame does not make the frames agree: where the 1 s frames of the A7S gave way to the 0.05 s ones, the short
  frames were 8 % darker, and 37 % brighter farther out (the cloud dims the corona and spreads part of its light around
  it). The stack stepped there, and every filter drew the step as a ring that follows the corona's brightness. When
  the sky changed during the totality, each frame now gets a smooth level field: a gain and a background against the
  common stack, fitted wherever the frame is linear over 64 pixels,
  with what all frames share over 512 pixels left as it is. The background is taken from each colour in proportion to
  its light, so the colour is untouched. A gain alone left a step of about 0.5 % in the master; with the background
  the exposures of the A7S agree within 0.3 %, and along the boundary isophote the master's fine level (12 pixels)
  dips no more than along other isophotes (1.8 times more with 1.4.0).
- **The change of grain where one exposure gives way to the next** (`ael/stack.py`, `stack.handover`). With weights
  proportional to the exposure time, a frame eight times longer kept most of the stack until the last tenth of its
  range: on the A7S the grain doubled across a band 0.08 solar radii wide, and WOW and ACHF, which normalise by the
  local noise, drew it as a thin dark contour even with the level matched. With `handover: 'gradual'` (the connectors
  use it) the taper adds to a frame's variance, as much as one frame of the next shorter exposure has at the middle of
  the taper, so the shorter exposure takes over across the whole taper (the connectors start it at half the range).
  On the A7S, in each of twelve sectors of position angle, the contour along the boundary isophote is now at most
  1.37 times the largest along the control isophotes (a sector fails above 1.5; with 1.4.0 it reached 10.8 times). At
  the second boundary (0.125 s to 0.05 s), which only one sector reaches, the NRGF and the master's fine level still
  show a contour there. The price: in the band where the exposures hand over (65–88 % of the long
  frames' ceiling) the grain rises up to twice that of 1.4.0 (0.132 % against 0.065 %), without exceeding the
  grain the shorter exposure already had just outside the boundary (0.160 %). The default (`'exposure'`) is unchanged.
- **Dust and hot pixels on the sensor** (`ael_auto.py`, `ael/stack.py`). Without flats, a dust shadow on the sensor
  repeats in a stack of frames placed apart on the sensor as a row of dark dots (on the A7S, shadows 20–65 % deep in
  each frame, dots 6 % deep in the stack). When the frames of an exposure sit at least 3 px apart, the engine finds the
  shadows on the frames themselves (each frame against the stack on its own sensor, high-passed, averaged over the
  frames: a compact part of the sensor at least 5 % darker at its core and 5 standard errors), and hot pixels with the
  noise measured around each pixel, in each exposure of at least three frames; their pixels leave every frame and are
  never replaced. The stack
  takes such a map (`stack.defects`) and, per exposure, `hot_pixels.by_exposure`; a smooth calibration field may be
  given on a coarser grid of cells.
- **Rings of the NRGF where the frame cuts the annuli** (`ael/radial.py`). An annulus that the frame's edge or the Moon
  cuts loses position angles, and its median and spread jump when a bright or a faint sector leaves it. With
  `partial_annuli='chain'` (the filter bank's NRGF uses it) each step of the profile and of the spread from one annulus
  to the next is measured on the 1-degree cells both annuli cover wherever those cells change; whole annuli, also cut
  short in radius, give exactly the old result. On a corona cut by the frame (the bundled test's) the variation along
  the radius at a fixed angle falls 3 to 8 times at the three angles the test checks (1.2 to 7.9 times every 15°). On
  the A7S, in fixed 15° sectors, the layer's median step at the radii where the frame cuts the annuli fell from 0.0136
  to 0.0074, below its step at control radii (0.0137); its vignetting (no flats) stays. Nothing is filled in: only the
  two curves the filter uses (the profile it subtracts and the spread it divides by) are bridged.
- **Five structure filters, outside the defaults** (`ael/filters.py`, `ael.filterbank.EXTRA`, Photoshop layers 10 to
  14), from a survey of the solar and astronomical image-processing literature made with Gemini (Google):
  `hessian_ridge` (ACHF iso 04 times the Frangi weight of curvilinear structure), `steerable_g2` (the second
  derivative steered across the local structure), `mmt` (the residual minus its median background at the fifth scale of a
  pyramidal median transform, all five scales weighed alike), `noise_gate` (ACHF iso 04 after Fourier noise gating in ln r and position angle) and
  `coherence_diffusion` (the 8–32 px band after coherence-enhancing diffusion). They are in neither `"all"` nor the
  defaults, and the connectors do not offer them: a recipe lists them by name. Judged by two independent optics of
  the 2026 eclipse, `steerable_g2` shows as much confirmed fine detail as ACHF iso 04 with less than half of the
  unconfirmed part (probably because its passband has no 1-pixel scale); on the same stacks `noise_gate` gives the
  same layer as ACHF iso 04 within 4 R☉ and `hessian_ridge` nearly so; on pure noise the diffusion draws strokes. A first, unpublished version of the median transform, and of the
  reduced copy the diffusion works on, cropped an odd row and stretched the rest back, which slid the coarse scales
  by about 12 px near the Sun and up to 23 px at the edges of the 2026 canvas: both now pad with no data to whole blocks, and a ramp on a canvas of odd size
  tests it. Seven tests are new. Details and measurements: `docs/STRUCTURE_FILTERS.md`.
- **PixInsight's linear master was black.** PixInsight 1.9.4 reads a floating-point TIFF whose last sample is NaN as
  all zeros, and rescales one whose values leave 0–1. The PixInsight connector's master is now written in 0–1 (DN/s
  over a power of ten, plus an offset when some values are negative, both written in the receipt and the closing
  message) with an alpha channel that is 0 where nothing
  was observed; its window is checked against its file.
- **The PixInsight dialog.** Darks and flats in two lists (also in the Photoshop connector: the engine takes `darks`
  and `flats`, still measures each file and leaves out one that is not what it was chosen as). «Advanced settings…»
  chooses any of AEL's 16 filters as layers and their opacity in the composite. Each item of «Make» says what it does,
  under the list and on its tooltip. The composite is saved (32-bit XISF) and shown in front. The Console names each
  filter and, while a step lasts, writes a line every 20 s. Windows are named in local time, like the run's folder. A
  box of its own, «Agentic Eclipse Library», invites you to try the whole library with an AI agent, with its GitHub address
  written as a web link (blue, underlined) that opens the page, and the MIT licence under it, with the whole
  disclaimer on its tooltip.
- **No call that PixInsight 1.9.4 calls deprecated.** The file chooser uses `filePaths` (not `fileNames`), the search
  for Python reads the environment through `System.getEnvironmentVariable` (not the global function), and the command
  that opens a web page is chosen by the script's platform directives (not by `corePlatform`): the Console warned at
  the first Run of each session. The dialog test reads the whole Console, from the script's first line, and fails on any call PixInsight
  calls deprecated (on the package of 0150ca0 it finds two), and on any function the scripts define twice.
- **Photoshop shows AEL's progress in its own progress window** (`plugins/photoshop-ael/`). On Photoshop 2026 for
  macOS the connector's own progress window (a ScriptUI palette) was never drawn while the script waited for the
  engine: the window server held it at 0 × 0 pixels, off screen, and only the spinning wheel showed that something
  ran. Photoshop's progress window is drawn at every update. Its first line names the step, its count and the time
  since **Make the image**, and moves every second; after 20 s on one step, a second line says that AEL is still
  working (a filter or writing the PSB can take minutes). **Cancel** stops AEL at the end of its step, or stops
  Python 15 s later, and nothing is opened. The test now asks the window server whether that window is on screen
  while AEL works, compares two pictures of it taken at least 12 s apart, and marks Cancel in the middle of a filter
  where Photoshop's answer to the button would mark it.
  Photoshop's ExtendScript reads `a ? b : c ? d : e` as `(a ? b : c) ? d : e`; the connector has no chained
  conditional left.
- **The Photoshop dialog as PixInsight's.** Darks and flats in two lists, **Advanced settings…** with AEL's 16
  filters and their opacities, the same filter line, a filter named in the progress as in the dialog, and the same
  box “Agentic Eclipse Library” with the GitHub address as a web link (blue, underlined; a click opens the page) and
  the MIT licence line, with the whole disclaimer on its tooltip. `tools/check_connectors.py` checks that both
  dialogs show the same licence line and the disclaimer of their `LICENSE`, and that both `LICENSE` files carry the
  same disclaimer.

## 1.4.0 — 2026-10-31

Two connectors run `ael` from inside PixInsight and Photoshop, from the RAW photos of a totality to a stacked image
with AEL's filter layers, and `ael` measures the geometry of an eclipse image on the image itself. **The connectors
still have to be tried by other people, on other computers and other eclipses:** on the author's Mac their engine
has been run on the photos of five cameras of two eclipses, and each connector inside its program on six frames of
one of them; in theory they should work elsewhere. Please report what you find. The Codex plugin goes to 1.1.4; the Claude Code plugin of this repository's marketplace and the Claude
plugin folder `plugins/claude-ael/` go to 1.4.0.

- **Geometry measured on the image** (`ael.geometry.find_disc` and `measure_geometry`, `python -m ael geometry`, and
  `--geometry auto` for `structure` and `polar`). It finds the lunar disc with no input, after the lunar detection of
  Francisco Bitto's *Eclipse Image Processor*: a closed, nearly round region without data (NaN, an alpha channel or
  exactly zero), or else the darkest disc inside a bright ring among the circles of a Hough search, refined on the full
  image with `fit_limb`. There is never a default circle: an image without a lunar disc is refused. The Sun is placed
  at the centre of the measured circle with its radius, and north, parity and plate scale stay unknown unless they
  are given; the geometry's note says what was measured and what was assumed. On real stacks of 2024 and 2026 the
  circle lands within 0.4–1.2 px of the measured Moon (or 4 px of the Sun, where only the region the Moon covered all
  along was left without data); on single RAW frames of both eclipses it holds from 1/8000 s to 2 s, unless the lunar
  disc itself is saturated; on 660 synthetic eclipses (lunar radius 25–420 px, Moon 1.00–1.08 times the Sun, off by
  up to the difference of the radii, partly outside the frame, saturated, colour or mono) it is within max(1 px, 1 %
  of the radius) in 631, and every failure is a Moon of 25 px.
- **One RAW engine for both connectors** (`python/ael_auto.py`, the same file in each; `tools/check_connectors.py`
  compares the two copies byte for byte). The person chooses the RAW photos of the totality and, if there are any,
  darks and flats mixed together; the engine measures everything else on the files and writes it in a receipt:
  - which files are totality frames, darks or flats (calibration files are sorted by their embedded preview, and
    every dark is checked again on its RAW data); frames that show the photosphere (Baily's beads, the diamond ring)
    or sunlight scattered near a contact stay out; one camera and one ISO per stack, the most frequent;
  - the black level on the sensor's covered border (LibRaw misreports it for the Canon EOS R6 Mark III), the top
    15 % of the range left out because some sensors stop being linear before they clip, a master dark for each
    exposure and a master flat;
  - the Moon of every frame on its limb, and the registration on the Sun: the corona of each frame, band-passed in the
    log between 1.36 and 3 solar radii, is correlated with the reference frame and refined by Gauss-Newton for the
    shift and the turn of the field; the lunar motion is fitted as a straight line in time on the frames the corona
    registered, and each frame is placed by its own limb minus that line (the 1/3200 s frames included). When the
    Moon and the corona do not make one straight motion (more than 1 px off it, or faster than the Moon can cross the
    Sun), every frame keeps its own corona registration and a frame without one stays out; shuffled capture times
    therefore leave the stack in place instead of moving frames;
  - one pointing of the mount per stack (a jump of more than 2 % of the sensor's diagonal starts another), so that
    no edge of a photo crosses the image;
  - one photometric gain per photo, measured on a polar grid of the corona; the gains are applied only when, once
    fitted, the photos still disagree by more than 3 % from cell to cell (thin cloud or haze crossing the field), and
    each photo's weight fades over the top half of its range, so that two exposures hand over without a step;
  - the Sun's radius from the lunar radius and the eclipse's magnitude (a table of the total eclipses 2008–2035),
    the camera's daylight white balance and its camera-to-sRGB matrix from LibRaw (a low Sun stays golden; an
    astro-modified camera comes out red), and AEL's three default filter layers, with the band that the Moon swept
    during the frames left out of every filter;
  - a new folder for every run, with the linear master as a 32-bit TIFF, a preview and the receipt.
- **`plugins/photoshop-ael/`, for Photoshop 2026.** A dialog with the two file choices and the output folder
  (Downloads the first time, with **Browse…**); the engine runs in the background with a progress window. The result
  is one layered 16-bit PSB written and verified by `ael.photoshop`; Photoshop reads it again and compares every
  layer's name, mode, opacity byte and visibility with what AEL wrote, and a difference stops the run. Photoshop's
  own composite of that file stays within 5 of 65,535 of AEL's (99.9th percentile 4), the effect of its 15-bit
  arithmetic.
- **`plugins/pixinsight-ael/`, for PixInsight 1.9.** One menu entry, **Utilities > Agentic Eclipse Library**, with
  one dialog. Its first operation, **Stacked image from RAW photos**, takes the same two file choices and output
  folder and runs the same engine: the same linear master and the same layers, opened as images with the PixelMath
  expressions that compose them, starting from the same floating-point values AEL starts from (0.504 of a 16-bit
  step from AEL's composite). Its other operations work on the active image, a linear stack made elsewhere:
  `structure` and `polar`, and AEL's filter layers. When PixInsight does not hold an image as its file stores it (it
  rescales a floating-point TIFF with values outside 0–1, writes NaN as 1.0 and reads a TIFF whose last sample is NaN
  as black), the bridge has AEL read the file itself.
- **Packages.** Each connector's `tools/build_package.py` writes a folder with the AEL engine inside (`runtime/ael`,
  checked byte by byte), synthetic demonstration files and a deterministic ZIP. Neither connector names an
  interpreter: each finds a Python that can import the AEL it carries and its dependencies, and both refuse an AEL
  older than 1.4.0. They need `rawpy` (and, optionally, `exifread`); no ExifTool.
- **Tested on the author's Mac** with the totality of 12 August 2026 (Vixen VSD90SS + Canon EOS R6 Mark III with
  893 darks and flats; Sony A7R III with a 300 mm lens, partial phases included) and of 8 April 2024 (Sony A7 III,
  Canon EOS 6D, Sony A7S): on the Vixen, the engine's placements lie within 0.16 px (median) and 0.73 px (largest) of
  an independent registration from the lunar limb and the DE440s ephemeris; on six Vixen frames both programs get
  the same linear master byte for byte and the same layer pixels. Known limits: an astro-modified camera keeps the
  factory colour matrix; a uniform dimming of the whole field (no cell-to-cell disagreement) is not corrected; the
  Sony A7S of 2024 (a 1,280 mm Questar without tracking, re-pointed, under cirrus) keeps a ring at the saturation edge
  of its 1 s frames; only macOS was tried.
- **`python/ael_workflow.py`** (shared, the same in both but for the program's name) keeps, for the command line,
  the linear master from calibrated TIFF or FITS frames: each frame's Moon and its corona, correlated at the Moon's
  scale, with the frames' times bounding how far the Moon can move. It registers shift only. On 15 Vixen frames its
  lunar velocity is the ephemeris's within 0.1 % where the RAW engine's is 4 % fast (on the Canon EOS 6D and Sony
  A7 III frames of 2024 the two tie); bringing that correlation into the RAW engine is the next step.
- **`tools/check_connectors.py`** fails when the shared parts of the two connectors drift apart (the engine, the
  helper, the demonstration, the builder, the two file choices and the output folder line of both dialogs), and runs
  both probes against stand-in AEL packages to check that each refuses an AEL older than 1.4.0.
- Measurements and tests: [`docs/VALIDATION_1.4.0.md`](docs/VALIDATION_1.4.0.md).

## 1.3.6 — 2026-10-29

Two corrections found by Francisco Bitto in his review of the AEL code (pull request #8). Values that were already
right do not change. The Codex plugin goes to 1.1.3; the Claude Code plugin of this repository's marketplace and the
Claude plugin folder `plugins/claude-ael/` go to 1.3.6.

- **`ael.render.soft_log` no longer returns −∞ for strongly negative values.** In float32 the sum
  `S/2 + sqrt(S²/4 + ε²)` cancels: −∞ for S = −10⁴ and ε = 1. Negative values now use the same function written
  without the cancellation, `log(ε² / (sqrt(S²/4 + ε²) − S/2))`; values at or above zero are computed as before, bit
  for bit. The docstring said the curve stays flat at `log ε` below the noise; it falls slowly, as `log(ε²/|S|)`, and
  now says so.
- **`ael.filters.mgn` no longer depends on the units of the input.** An absolute floor of 1e-12 on the local spread
  changed the layer by up to 0.40 when the input was multiplied by 1e-8. The floors are gone; in ordinary units the
  MGN is bit-identical to 1.3.5, and at 1e-8, 1e-4 and 1e4 times the input it agrees within 1e-4.
- **Contributors:** Francisco Bitto and his Eclipse Image Processor, which stays in his own repository. Eduardo Piñas
  and Codex are co-authors of a commit, so that GitHub lists them among the contributors; the README names Claude next
  to Codex.
- Measurements and tests: [`docs/VALIDATION_1.3.6.md`](docs/VALIDATION_1.3.6.md).

## 1.3.5 — 2026-10-28

The author's decision on the WOW layers, and the names of the Photoshop layers. The `ael` operators do not change. The
Codex plugin goes to 1.1.2; the Claude Code plugin of this repository's marketplace and the Claude plugin folder
`plugins/claude-ael/` go to 1.3.5.

- **The edge-aware WOW is the default WOW layer** (`wow_edge_aware`). It is the layer called WOW bilateral in 1.3.4: the
  operator of the author's own WOW layer, with range weights taken from a guide. It takes the name Auchère et al. (2023)
  give to their variant of WOW with a bilateral smoothing. `wow_bilateral` is still accepted as its old name, in recipes
  and from Python. The author chose it after looking at his own 2026 image: there it keeps the lunar limb clean, and he
  sees no rings. The choice is declared against the numbers of 1.3.4: on the author's Sony it fails the worst 45° sector
  of Edu's gate (up to 18–20 % of the clear detail inverted, against a limit of 10 %) and the ring gate, which the plain
  WOW passes. Under the rule fixed before those gates the default would not have changed; it changed by the author's
  decision.
- **The plain WOW (`wow`, the default of 1.3.4) is optional.** A recipe that lists it without the edge-aware WOW keeps it
  visible at 0.37; listed next to it, it is a hidden layer to compare with.
- **Recommendation** (the author's, from his 2026 image; it agrees with Auchère et al. 2023, who found that the
  edge-aware variant gives better results with spikes or edges): where the corona data reach the lunar limb, use the
  edge-aware WOW, because the plain WOW draws concentric rings and a band of weaker texture there. If you prefer the
  plain WOW further out, where it keeps faint fine detail more faithfully, use both layers and blend them with a
  feathered mask: the edge-aware WOW next to the limb, over at least the first 0.5 R☉ (in the author's image the rings
  of the plain WOW reach about 200 px from the edge of the data, 0.45 R☉), the plain WOW beyond, and a feather of
  several tenths of R☉, so that the change of texture leaves no radial frontier. Blend them as two layers with masks
  in Photoshop, never inside one layer. This blend has not been measured yet.
- **Photoshop layer names.** The layers of `corona.psb` take the names of the author's own files: the number is the
  family, in the order of his stack (00 for the display base, then 01 NRGF, 02 RHEF, 03 MGN, 04 ACHF and 05 WOW), a
  letter tells the variants of one family apart from the bottom up, and the name ends with the parameter that
  distinguishes the layer. The defaults give `01 NRGF`, `05 WOW edge-aware` and `04 ACHF iso 1–16 px`. The layers keep
  the order of the recipe. The receipt keeps the code name of every layer (`parameters.layers[].name`, with the
  Photoshop name in `.layer`), and so do the file names of the arrays. `ael.develop.layer_names` returns the names.
- **Contributors.** Eduardo Piñas (@edu27) is credited with his full name, at his request (issue #4).
- Tests: the defaults, the old-recipe and the sign tests use the new name and default, and a new test checks the layer
  names; selftest 108 of 108. Checks and limits: `docs/VALIDATION_1.3.5.md`.

## 1.3.4 — 2026-10-28

Three reports by Eduardo Piñas (@edu27): a real-data check of issue #4 and issues #9 and #10. The `ael` package changes its
default WOW layer and the display of its ACHF layers, and rebuilds WOW bilateral. The Codex plugin goes to 1.1.1; the
Claude Code plugin of this repository's marketplace and the Claude plugin folder `plugins/claude-ael/` go to 1.3.4.

- **A new default WOW layer** (issue #4). WOW bilateral, the default Overlay layer up to 1.3.3, does not follow faint
  fine detail: with two independent half-stacks of the author's 2026 data (the layer of one against the band-pass of
  the other), its fine detail correlated at 0.08–0.20 with the data's own and 38–46 % of the clear detail came out
  inverted, as Edu measured on his frames. The default is now `wow`, made by `ael.filterbank.wow_measured`:
  - the noise of scales 1–3 is measured beyond 6 R☉ (`ael.filters.noise_factors`), relative to scale 0, and the coarser
    scales are extrapolated, half per scale. With the white-noise factors of 1.3.3, the correlated noise of a real
    stack (6–15 times white noise at scales 1–3, 2–8 px, on the 2026 fusion) was whitened into coarse blotches in the
    outer field. With 20 000 observed pixels or fewer beyond 6 R☉, or nothing left to measure there, white-noise
    factors are used and the parameters say so;
  - from scale 3 up, the local mean along each circle around the Sun is removed (a Gaussian of 45°): the radial curve
    subtracted before the WOW leaves ring-shaped residuals (up to about ±0.5–0.8 % in ln L at 3–9 R☉ on the 2026 data)
    that plain WOW turned into a dark ring at 4.75 R☉, marked by the author; a curve with denser knots made it worse.
    A narrower window (10°, in a first draft) darkened the circle beside compact bright features;
  - at an edge of the data (the Moon, an excluded band, the frame) the starlet averages symmetric observed pairs only,
    and each scale from 8 px up enters with the observed fraction of its kernel: a kernel cut by the edge sees one side
    only, and drew a level of up to ±6.6 % in the first 24 px outside the excluded lunar band of the 2026 data (found
    when this release was applied to the author's own final image);
  - the display spread is measured at 1.1–2 R☉, and the starting opacity stays at 0.37 (`ael.develop.DEFAULT_OPACITY`).
    At that opacity the new layer has about the fine contrast of WOW bilateral at 1.1–2 R☉ and less beyond (0.62 of it
    at 2–4 R☉, 0.33–0.39 at 4–8 R☉ on the author's data): the default image is softer there.
  On the author's data it passes Edu's gate (ρ 0.77–0.84 and 1.3–2.9 % inverted; in the worst 45° sector ρ ≥ 0.65 and
  at most 9.2 %, against a limit of 10 %), and the ring check on the author's fusion flags no ring (its lowest ring
  level at 4.3–5.1 R☉ is −0.004, where plain WOW made −0.036).
  `wow_bilateral` is still available and keeps its starting opacity of 0.37; a recipe that lists it without the new
  WOW keeps it visible, as in 1.3.3. The plain WOW of 1.3.3 is replaced.
- **WOW bilateral, rebuilt with guided range weights** (issue #4). `wow_bilateral` is now the operator of the WOW
  bilateral layer of the author's own 2026 image (B3 scales over symmetric observed pairs with range weights, eight
  scales, linear input, the local level of each scale removed), with one change: the range weights of each scale come
  from that scale smoothed without range weights, and the mean still comes from the data. In the scene of issue #4
  (flat profile, no noise) the faint pattern now comes out at +0.35; with range weights from the data the same
  operator gives −0.32, and WOW bilateral up to 1.3.3 −0.27. On the author's Sony, with Edu's gate, 3.9–5.3 % of the
  clear detail comes out inverted per ring (1.3.3: 38–47 %), but up to 17.9 % in the worst 45° sector, over the limit
  of 10 % (crosswise, one stack against the other: 5.3–8.3 % and up to 19.6 %), and the ring gate flags rings at 2.5
  and 4.4–4.7 R☉ (up to 0.017). It is therefore not the default, and
  issue #4 stays open for its worst sectors. It is the layer that keeps a lunar limb clean where the data reach it
  (next item); the author chose it for his own image.
- **The default WOW next to a lunar limb that the data reach** (not fixed). In the author's final image the corona data
  reach the Moon's limb: the band the Moon swept during totality was rebuilt frame by frame from clean data. There the
  default WOW draws concentric rings in the first 30 px from the edge of the data (2.9–3.4 times its own level far
  from the limb, in 15° sectors; the author's WOW bilateral layer: 1.4) and a band of 20–30 px where its texture is
  weaker (6 px from the edge, 0.4–0.55 of the texture far out; the author's layer: 0.7), with streaks along the limb.
  Ablations point mainly to its noise floor (next to the limb the data are single-instant frames, noisier, and the
  measured floor follows that noise) and to its log input. For such data, use `wow_bilateral`.
- **The ACHF layers no longer burn next to the limb** (issue #9). `display_detail` used one spread for the whole
  image. When the sky is left in the stack, that spread is set by the faint outer field and the detail near the limb
  saturates: on the author's calibrated map with its sky model added back, 27 % of the pixels at 0 and 60 % at 1 at
  1.08–1.2 R☉. The ACHF layers now take a level and a spread per ring (`display_detail_rings`), which also evens their
  contrast across radius. `"achf_display": "global"` in a filters recipe, or `make_filter(..., achf_display='global')`,
  keeps the 1.3.3 display. The per-ring display does not change the sign problems of the other ACHF variants.
- **`ael.gates.fine_detail_fidelity`**, the real-data gate Edu proposed (optional, for anyone with two independent
  stacks): a filter-free band-pass reference accredited ring by ring with a rotation null, the layer of one stack
  compared with the reference of the other, and the worst sector. Its default rings leave out the ring next to the
  Moon (1.12–1.2 R☉), where on the author's data the reference fails its own null.
- **Mirrored frames** (issue #10): `ael.coronagraph.scan_mirror` and the `"scan_mirror"` recipe key (always with the
  12° high-pass; validated against LASCO C2). `ael motion` recipes read `"mirrored"` and refuse unknown keys before
  writing anything; it was ignored without warning, and since no output of `ael motion` carries a position angle, no
  1.3.3 result changes. The coronagraph skill starts from the optics (an odd number of reflections mirrors the image)
  and decides the parity on the fine detail. A second check is optional.
- Tests: 23 new, each with a negative control (16 in `ael/_tests/test_lessons.py`, six in `test_coronagraph.py` and one
  in `test_ael.py`); selftest 107 of 107. Checks and limits: `docs/VALIDATION_1.3.4.md`. Edu's case:
  `docs/FIELD_LESSONS.md`.

## 1.3.3 — 2026-10-18

A contribution from outside the project, merged as one, and a rule for all of AEL. The `ael` package does not
change (its version number only; 84 of 84 tests). The Codex plugin goes to 1.1.0; the Claude Code plugin of this
repository's marketplace and the Claude plugin folder `plugins/claude-ael/` go to 1.3.3, with seven skills. That folder,
built from the Codex plugin by `tools/build_claude_plugin.py`, is in a library release for the first time.

- **A contribution by Raúl Hussein**, with RAW frames from Oscar Maseda and Carlos Oltra (pull requests
  [#5](https://github.com/PeterWar/Agentic-Eclipse-Library/pull/5),
  [#6](https://github.com/PeterWar/Agentic-Eclipse-Library/pull/6) and
  [#7](https://github.com/PeterWar/Agentic-Eclipse-Library/pull/7), merged as one):
  - **`skills/eclipse-astrophotography/`**, a seventh skill, also in both plugins: a whole eclipse case from the
    chosen frames to an editable master the photographer accepts. It brings rules already in AEL into one route
    and adds a stage table, five geometry and support roles and a case closeout.
  - **`docs/ASTRO_THREE_CAMERA_CASE_STUDY.md`**: Sony, Nikon and Canon cases of the same eclipse. The data are
    private; the study says what cannot be reproduced from this repository.
  - **`docs/FIELD_LESSONS.md`: the NRGF description follows 1.3.2.** The profile is a local cubic Hermite curve
    through slope- and curvature-corrected nodes; only the spread uses PCHIP, on its logarithm. The old sentence,
    written for 1.2.1, was still in the 1.3.2 release and in Codex plugin 1.0.1.
- **A rule for all of AEL: correct each optic before fusing.** Different lenses, telescopes or cameras are never
  combined until each one's calibrated distortion correction has been applied, not even for a presentation
  (`AGENTS.md`, rule 11, and `docs/DEVELOP.md`). The new skill and the case study say the same.
- **Changes by the maintainer on top of that contribution:** colour propagated for display is a declared
  reconstruction in its own layer; the skill's links point to the copies in the package; the credit block moves from
  "Credit" to the README's Contributors section, and the authorship clauses in the skill and the case study become one
  line and a short Contributors section; the case study gains a maintainer's note on what came from private scripts;
  both plugins, the Codex receipt and the workflow counts are brought up to date.
Also since 1.3.2:

- **README: "What this plugin runs, fetches and sends".** The packages that `pip` installs, the public coronagraph
  data that one skill downloads after the user approves it, the Skyfield ephemeris, and two research scripts that
  reach the network: a star-catalogue download and the OpenRouter client the project used to consult other models.
- **`postprocessat-corona`:** the line about the author's private tool for consulting Codex is removed from the skill
  and from its two older copies in `references/`, with an "Editat per a la publicació" mark.

## 1.3.2 — 2026-10-16

In October 2026 Chris Gilly (NorthWest Research Associates), first author of the RHEF paper (Gilly & Cranmer
2025), reviewed the draft of the author's paper *A Faithful Corona* and this library. This version answers his
review. His synthetic test, a corona falling as r⁻³ with faint structure, repeated on 1.3.1, showed that its NRGF
still left rings. The sixteen filters of `ael filters` keep their names; the NRGF output changes where the radial
profile is steep.

- **Reduced NRGF profile bias in the tested scenes.** In 1.3.1 the ring profiles were smoothed with a plain Gaussian
  (`smooth_bins=3` in the filter bank). On a steep, curved profile that biases the mean (about 1 % of the brightness,
  half a ring sigma with 2 % structure, 0.2 R☉ above the limb of a 120-pixel Sun) and leaves broad false rings. Now:
  - each 2-px annulus gives a node at the mean radius of its own pixels, with the profile's slope and curvature
    removed inside it; both come from the neighbouring median nodes (a quartic, and a cubic next to the ends of a run);
  - a local cubic Hermite curve through the nodes gives the profile at every pixel's radius; the spread is measured
    about it and interpolated without overshoot;
  - each run is modelled on the values and on their logarithm (or on asinh when a subtracted sky takes it through
    zero), and keeps the model that fits it better;
  - the filter bank no longer smooths the nodes, and `make_filter('nrgf')` keeps pixels at or below zero;
  - no output in runs of fewer than four annuli, in annuli where half the pixels share one value (zeros, clipping,
    coarse integers), or where the residuals, once a smooth function of radius is removed, have no part above one
    float32 step (structure with mirror symmetry about a centre on the pixel grid is kept). That smooth function is
    fitted twice, to the residuals and to the values, in radial bands that each hold four different radii or more;
  - the new NRGF works on exact (float64) radii: a float32 radius, times the slope of a steep radial ripple, passed
    for angular signal.

  With 2 % angular structure on an r⁻³ profile, the concentric ripple stays at the sampling floor of the flattened
  input (1.00×; 1.3.1: 1.9–2.5×; 1.2.0: 10–12×). Next to a gap in the data, the median of the 1.3.1 NRGF was −2.8 and
  +2.1 sigma on the two sides; it is now 0.000. On a clean structureless corona every annulus averages within 0.06
  sigma (Sun of 60 to 200 px, noise 10⁻² to 10⁻⁴, median statistic). Faint structure (10⁻⁴) on r⁻³ or on an exponential
  falling six decades is recovered (correlation 1.00). With the robust statistic (the default), one bad pixel 10 to 10⁷
  times too bright changes the layer outside its own annulus by less than 0.004 sigma; with the mean statistic it
  moves the next annulus and, less, the one after, as in 1.3.1. Constants, straight profiles and smooth noiseless
  radial profiles give no output in the tested scenes; a noiseless radial feature a few pixels long can still give
  output around a small Sun, and on a very clean stack radial structure a few annuli wide stays in the layer as
  rings (limits in `docs/VALIDATION_1.3.2.md`).
  The new operator takes about five times as long. With the same arguments, `spread_about='bin'` in
  `ael.filters.nrgf` gives the 1.3.1 output bit for bit; `make_filter` has no such option and no longer smooths
  the nodes. Details and limits: `docs/VALIDATION_1.3.2.md`.
- **Upsilon with an exponent for each side**: `ael.filterbank.upsilon(q, low, high)` (eq. 2 of Gilly & Cranmer
  2025; exponents must be positive, missing values stay missing), and `make_filter(..., upsilon_curve=(low, high))`
  for any RHEF layer, including the local ones (refused for other filters).
- **`docs/PAPER_AND_LIBRARY.md`**: what the published layers of the paper did and what the library does, filter by
  filter (input channel, rings, statistics, limits, blend), the algebra of blending a layer centred on mid grey,
  and the sky and extinction that ring filters turn into structure.
- **New controls** (`ael/_tests/test_review.py`): faint structure on a steep profile against the sampling floor,
  with the 1.2.0 operators and the 1.3.1 NRGF as negative controls; the blend algebra; the Upsilon curve; a
  structureless corona through the ring filters (no rings, no seams at the sector nodes; positive controls); the
  local RHEF with Upsilon; the NRGF on constants, next to a gap and with an outlier; faint annuli beside bright
  ones; the explicit Upsilon option and its refusal for other filters; a clean corona, a profile with a dip, a
  sky-subtracted corona, faint structure over six decades, straight, curved, stepped and purely radial profiles,
  subnormal values and strong streamers; the filter bank without node smoothing on a 15-px Sun; bad pixels, data
  edges inside an annulus and runs of one to five annuli; ties (zeros, clipping, 8-bit data); a sky subtracted too
  deep; the unit of q and the `min_count` boundary; symmetric structure about a centre on the pixel grid; an input
  negative everywhere; a bright pixel with the mean statistic; noiseless radial profiles around small Suns. 84 of 84
  tests; 43 of 43 mutations detected. The NRGF went through twelve rounds of review by another AI coding agent
  (Codex) and two adversarial checks by AI agents (independent readers and a verifier); their scripts are rerun
  on the final code (`docs/VALIDATION_1.3.2.md`).
- The test of the solar route uses the IERS tables bundled with Astropy, so the self-test also passes offline.
  Offline use of `ael.extinction` with a site and a time needs the same two settings:
  `iers.conf.auto_download = False` and `iers.conf.auto_max_age = None` (`docs/VALIDATION_1.3.2.md`).
- The radial rank (RHEF), with continuous statistics since 1.3.0, already reaches the sampling floor on the same
  scene (0.45–0.88×); unchanged.

## 1.3.1 — 2026-10-13

Documentation and new controls from the field report of NLFotografia
([issue #1](https://github.com/PeterWar/Agentic-Eclipse-Library/issues/1)). No filter, stacking or
coronagraph code changes its output.

- `docs/FIELD_LESSONS.md`: the case (an FRA400 and a camera at several focal lengths and framings, without
  darks or flats), kept apart in three lists: what the case reported, what was checked in the package, and
  what was reproduced in the package and is not fixed yet. The skills for first steps, post-processing and
  artefact repair point to it, and the README credits it.
- New tests for the sixteen filters of `ael filters`, on one synthetic scene (a ring-free corona with angular
  structure, the Moon on the Sun's centre, a straight coverage edge): two-pixel grooves and a 2–16 px ring
  metric over whole rings at the limb, in the middle and in an outer zone clear of the edges, and in 45° sectors
  of the middle and outer zones, with positive controls (the old stepped NRGF at 2 and 10 px, rings of 8–10 px
  added to a layer); support band by band from the limb and from the edge; and, with 0.3 % noise, a faint
  injected pattern returned with its sign and within ±25 % of its 1.3.0 strength. WOW bilateral is left out of
  the sector and detail checks, for the reasons in its issue.
- Two limitations found while checking the report, reported and not fixed: ACHF and WOW make bands along the
  edges of the data (the lunar limb when the Moon is off the Sun's centre, and straight frame or coverage
  edges), mainly from the Sun-centred radial profile (issue #3); and WOW bilateral can return faint
  fine detail with the opposite sign and draws isophote lines on a smooth, noise-free corona (issue #4).
- `ael stack` is documented as writing no propagated variance and as registering with affine transforms
  (correct each optic's distortion first).

## 1.3.0 — 2026-10-13

Coronagraph checks and differential extinction, plus the fixes prepared as 1.2.1 (never released
on their own). Research notes 180 and 185 and the code behind them are added to `3-RECERCA/`.

### Coronagraph comparison (`ael.coronagraph`, `ael coronagraph`, skill `coronagraph-comparison`)

- `SolarFrame`: solar coordinates of each image as seen by its own observer, with axes that may be
  non-perpendicular (an affine star plate) and an exact 2×2 inverse; built from an `ael` geometry and
  the P angle, an affine plate solution, a helioprojective FITS header (K-Cor level 2, AIA level 1.5)
  or three pixel positions (LASCO level 0.5 through sunpy). `rsun_arcsec` gives each observer's Sun.
- Structure: `unroll` (optional supersampling; nothing interpolated across missing data), `nrgf_rows`,
  `angular_profile`, `angular_highpass`, `circular_correlation`, `rotation_null`, `compare_structure`
  (zero and best rotation, a null from 30–330° rotations, fine detail below 12°), `dark_sector` for an
  occulter pylon (only the dark run that contains the seed angle) and `subtract_low_harmonics` for
  displaying LASCO level 0.5.
- Brightness in mean solar brightness: `thomson_polarization` (van de Hulst coefficients integrated
  along the line of sight; Baumbach–Allen, Saito or any density), `kcor_total_msb` (K-Cor pB/p plus
  the F corona), `k_band_transfer`, van de Hulst (1950) K and F coronae, `lasco_c2_msb_per_dn` with the
  Colaninno & Howard (2015) and SolarSoft calibrations, `cell_medians` (each image in its own frame,
  no resampling; `drop_touching` drops a cell that touches the lunar-motion band), `level_ratios` and
  `ratio_band` (the asymmetric 1σ band of a ratio).
- `python -m ael coronagraph --config ... --out ...`: declared structure comparison with a JSON
  receipt and one check sheet per reference; every input is read and checked before anything is
  written. Template: `examples/coronagraph_config_template.json`.
- Known-truth tests (20): the affine trap (3.3 px at the limb, ~20 px at 6 R☉), SOHO's larger Sun,
  the P angle (frames and command), an affine celestial plate, helioprojective headers (`RSUN_OBS` or
  `DSUN_OBS`), agreement and a recovered 5° rotation, a negative control (another corona) and the same
  broad shape with other rays, blindness to a radial tone curve, the pylon (across 0°, longer than 180°,
  inside the command), the polarisation against a quadrature to infinity, the published van de Hulst
  constants, K + F, the band transfer, the C2 calibrations in 2026 and 2013 with summing and polariser,
  medians and dropped cells, the ratio band, binning, masks and every refusal of the command. All 27
  deliberate mutations of the module tried before release make at least one test fail.
- After an independent review: the line-of-sight integral uses SciPy (the package still runs on
  NumPy 1.24) and goes to 2000 R☉ (stopping at 20 R☉ had raised p by 6 % at 8 R☉); the P angle is
  required; overlapping rings, unknown keys at any level, a geometry for another canvas and duplicate
  reference names are refused; the receipt hashes the recipe, geometries and masks and has gates;
  missing values are written as `null`.
- Checked on the 2026 data (`docs/VALIDATION_1.3.0.md`), from the research's calibrated map (a FITS file
  binned 2×2, not distributed): it reproduces the research ratios within 0.003 for LASCO C2 and 0.009 for
  K-Cor, and reads the plate's 90.43° from the map's own FITS header.

### Differential extinction (`ael.extinction`, `ael extinction`)

- Add `ael.extinction` and `ael extinction --config ... --out ...`: differential atmospheric
  extinction across the field under a low Sun. Per-pixel air mass from the site and time
  (astropy: the Sun's apparent altitude with refraction and the zenith's position angle,
  projected with the image's north/east vectors or a plate solution), or directly from the
  Sun's apparent altitude, the zenith direction and the plate scale. Air mass of Kasten &
  Young (1989), on apparent altitude; `NaN` below the horizon.
- The correction works in linear light after subtracting the sky:
  `(I − sky)·10^(0.4·k·(X − X_ref))`, with `X_ref` the air mass at the Sun or at the
  photometric zero point. Achromatic by default (colour ratios unchanged); one `k` per channel
  is optional and changes colour. `k` is an input; `dimming_k` measures it from the dimming of
  the corona between same-exposure frames of totality and refuses pairs too close in air mass.
- Consistency tests instead of a fitted `k`: `ring_dipole`, `k_nulling_dipole` and the gate
  `k_consistency` (one `k` must cancel the zenith dipole against a reference without
  atmosphere in every ring, with no radial trend). Documented lesson: sky and extinction are
  degenerate; fit the sky where the corona is negligible (e.g. r ≥ 8 R☉).
- Known-truth tests on synthetic coronae: exact recovery with the true sky; recovery within
  0.5 % with a sky plane fitted beyond 8 R☉ when no corona is there; negative tests where a
  sky plane fitted on uncorrected data absorbs the extinction dipole of the corona tail, a
  constant sky estimated at 3–4 R☉ contains corona, and a constant sky misses a sky gradient
  (all three detected by the same gate); air-mass sanity checks (zenith, horizon,
  plane-parallel limit, symmetry about the vertical, three equivalent orientations, the
  astropy and plate-solution routes).
- The sky may be one value, one value per channel, or an (H, W) or (H, W, C) map, on images
  of any height (the correction runs by blocks of rows; a constant sky is never sliced). The
  command checks every input and computes every output before it creates the output
  directory, and refuses an existing one. Regression tests cover each sky form with several
  block sizes and the refusals.
- Fix `render.sky_background` on noise-free data: the robust scale was zero and a strict
  comparison clipped every pixel, returning a zero sky without warning.

### Documentation and research

- `docs/FIELD_LESSONS.md`: coronagraphs (structure is not brightness; pB is not what a camera sees;
  two C2 calibrations; asymmetric bands; each observer's Sun), a rotational-gradient
  (Larson–Sekanina) layer that copies rays, and adding layers to someone's file without rewriting
  theirs (psd-tools re-serialised an adjustment-layer record). `ael.photoshop` says it only writes
  new files.
- Research notes 180 (structure against SDO/AIA, LASCO and K-Cor) and 185 (corrections to the
  absolute calibration and differential extinction), and five research folders in `3-RECERCA/tools/`:
  `comparacio_sdo_lasco_20261001`, `msb_calibrat_20261011`, `extincio_diferencial_20261012`,
  `larson_sekanina_20261002` and `v128_extincio_20261012` (the byte-preserving PSB writer). Notes
  181–184 start from or build on other photographers' images and presentations and are not published.
  Names of private correspondents, the words of a private message and a private link were removed from
  three passages of note 180, one of note 185 and a few lines of their code; each edit in a note is marked.
- Six skills: `coronagraph-comparison` is new; the first-steps skill points to it.
- `docs/EXISTING_EDIT_CASE_STUDY.md`: a case study on adding adjustable filters to an existing edit, contributed
  by NLFotografia ([pull request #2](https://github.com/PeterWar/Agentic-Eclipse-Library/pull/2)).

### Fixes and lessons prepared as 1.2.1 (2026-10-06)

- Fix radial lookup discontinuities in both NRGF variants and four RHEF variants.
  NRGF evaluates measured annular statistics continuously; RHEF interpolates
  log-intensity quantile functions before inversion. No spatial image blur.
- Replace hard-clipped asinh display with a shared soft highlight shoulder and
  independently scale the hidden 16-bit linear reference. Effective parameters
  and clipping/negative-channel counts are recorded; signed float HDR stays authoritative.
- Add explicit `stack.canvas: "reference"` alongside the existing union default,
  preserving the agreed native rectangle without per-project monkey-patching.
- Add installed regression tests: frozen 1.2.0 ring-producing negative operators,
  seeded angular detail, missing/constant/tied data, bright PSB pixels and receipts,
  native flat-before-warp calibration with a wrong-stage control, and canvas choice.
- Implement the planned goal-first guidance in both `AGENTS.md` and the first-steps
  skill. Review three sample first replies (missing, explicit and unsure goal);
  this is a manual instruction review, not an independent model benchmark.
- Document astromodified colour assumptions, exposure-name disagreements, separate
  lunar/earthshine sources, native Photoshop checks and the limited dust pilot.
  The experimental dust fitter is not promoted to an automatic cleanup command.

## 1.2.0 — 2026-10-03

- `ael stack`: one-pass CFA interpolation, explicit calibration and affine registration,
  full union canvas, geometric coverage, shared saturation taper and optional two-band
  weighting with frozen cloud corrections. Persistent hot-pixel detection uses local noise.
- `ael filters`: the three first-step filters by default, sixteen portable variants on
  request, observed-domain masks, explicit display parameters, optional verified 16-bit PSB.
- Isotropic ACHF subtracts a smooth radial log-luminance spline before high-pass;
  Multiply layers retain the base's limb alpha. No saturated-pixel reconstruction.
- Selftests ship inside the wheel and work outside the source tree.
- Includes the previously local motion GIF changes: common recipe/grain and unchanged
  grain-uniformity and concentric-band gates. A known mixed-instrument run measured
  1.105 against a 1.10 grain threshold and remains a failed gate.

See `docs/DEVELOP.md` for parameter conventions, differences from historical filter
recipes and limits. Registration, physical calibration and spatial cloud-map fitting
remain explicit upstream tasks. File integrity is distinct from native application
and scientific validation.
