# Stacking, extinction and filter layers

`ael stack` and `ael filters` turn a **declared recipe** into reproducible files.
They do not infer the observing site, alignment, linearity ceiling, colour calibration
or cloud transmission from a folder of RAWs. An agent measures those first and writes
them into JSON. All paths in a recipe resolve relative to that JSON, not the shell's
working directory. Every output directory must be new.

```sh
pip install ".[raw,photoshop]"
ael selftest
ael stack --config stack.json --out stack_run/           # read its "seams:" lines before filtering
ael extinction --config extinction.json --out ext_run/   # optional: low Sun
ael filters --config filters.json --out filter_run/
ael seams --input stack_run/linear.npy --against previous_run/linear.npy --geometry stack_run/geometry.json \
          --valid stack_run/valid.npy --out seams_run/   # after a change of recipe: the lines it introduced along the limb
```

## Stack recipe

See `examples/stack_config_template.json`. Use totality frames from **one optical
train and one ISO**, with a registration measured on coronal structure after removing
the radial gradient. A different optical train requires its calibrated distortion
correction before combining it, even for a presentation; a free affine is not a substitute.

Each frame supplies:

| Key | Meaning |
| --- | --- |
| `path`, `kind` | RAW (`raw`, default), Bayer NPY/FITS/TIFF (`bayer`), or linear native RGB array (`rgb`) |
| `pattern` | For `bayer` only: a 2x2 array of R/G/B letters with two G sites. A file that another program already demosaiced may still hold the untouched raw sample of each colour at its own Bayer site (as in the Siril FITS in issue #12). Verify this against the source before extracting the mosaic and using `bayer`. Otherwise the demosaicing pattern can build up as a 2 px crosshatch in an undithered RGB stack. Supply the pattern of the stored array. A vertical flip swaps the two pattern rows only for an even image height. A horizontal flip swaps the columns only for an even width. AEL reads FITS rows as stored and does not apply `ROWORDER` |
| `iso`, `exposure_s` | Declared ISO and positive exposure duration; exposure is divided exactly once |
| `black`, `white` | Measured native DN, scalars or native-shaped arrays; never guessed from libraw |
| `linearity_fraction` | Linear ceiling as fraction above black, default .95; **measure it for your camera** |
| `reference_to_input` | 2x3 affine, **reference pixel centres → native input pixel centres**, full resolution |
| `moon_xy`, `moon_radius_px` | Moon geometry of this exposure in its native visible sensor coordinates. **One radius in reference pixels**. Set each native radius to that value times the square root of the absolute determinant of the linear 2 by 2 part of `reference_to_input`: the Moon keeps its size during a totality. Measure it on the shortest exposures, where nothing burns; on a long exposure the inner corona spills over the limb and the disc measures smaller. Each frame keeps its own `moon_xy`. `ael coverage` and `ael stack` say so when the radii differ by more than 1 px (a line `moon: WARN`, `parameters.moon_radius`, gate `one_moon_radius`): such a frame is taken to show corona where it shows its own Moon |
| `dark` | Optional pedestal-inclusive master dark in native DN, matched to exposure and ISO; default black |
| `flat` | Optional positive, normalised flat in native geometry; divided before resampling |
| `flux_scale` | Measured positive scalar relative throughput, default 1 |
| `transmission` | Positive native-shaped multiplicative transmission field, or scalar; default 1 |
| `background` | Native DN/s additive background **after dark/flat**, default 0 |
| `cirrus_fraction` | Measured fractional RMS of the coarse cloud structure, default 0 |

RAW reads use the visible area reported by rawpy; no automatic crop is made.
Coordinate (0,0) is the centre of the first visible pixel. For registration measured
on 2x2 superpixels, convert once with `ael.stack.full_resolution_affine`. It includes
the .5-pixel centre convention; applying another -.5 would shift the result.
`geometry.shape` is the native reference shape. Its solar centre must be independently
measured or come from ephemerides; do not silently use the Moon's current centre.

By default the canvas is the union of complete registered sensor footprints.
Set `stack.canvas: "reference"` to keep the full native reference rectangle with origin (0,0);
the output geometry retains its native centres. This does not invent coverage in gaps.
Choose the field with the owner before processing an existing image. CFA planes are
interpolated directly to it, once, without demosaicing first. The two green planes
are averaged with their own support. At each pixel, all colours use **one taper**,
set by the raw plane nearest the linear ceiling. The taper is outside the
normalised interpolation. No reconstruction is made where every exposure clips.

`stack` settings:

- `base_instant` (**required**): the instant whose Moon the picture shows. `"first"`, `"middle"` or `"last"` of
  the Moon's path over the frames; `{"frame": name or index}`; `{"position": p}` (0 the first Moon, 1 the last;
  outside 0..1 the path is prolonged); or `{"moon_xy": [x, y]}` in reference pixels (with `"moon_radius_px"` if
  it is not the frames' median). **Ask the user; do not choose for them.** Its Moon goes to `geometry.json`.
  A frame may carry `time_s`: with it in every frame, "first" is the earliest, not the first of the list.
- `empty_pixels`: what to do when corona beside the base Moon is within `moon_guard_px` of the limb in every
  frame. `"stop"` (default): nothing is stacked and the message says what to tell the user. `"keep"`: those
  pixels stay without data (`empty.npy`). `"fill"`: they take the corona of the frames that show them beside
  their own limb, from `fill_min_distance_px` of it (0): observed light blurred by the limb (`limb_fill.npy`).
  Pixels that every frame has under its Moon cannot be filled.
  **The filled pixels are darker than the corona beside them, and `"fill"` does not correct it.** The limb takes
  light from the pixels next to it (2026 train, measured where later frames give the truth: half at the limb, a
  quarter at 1 px, a tenth at 2 px), and a detail filter draws a line along that step. Look at the first pixels
  beside the Moon in every filter layer before delivering, and say what you see. Dividing that loss out needs
  each frame's own limb to a fifth of a pixel, lunar relief included: with a circle or an ellipse the loss at
  1 px went from 0.55 to 0.84 between 15-degree sectors; with the relief, from 0.72 to 0.79. It also needs the
  limb of each colour (a low Sun shifts the red and the blue Moon by half a pixel) and the camera's own colour
  matrix, not a fitted one. The library does not do this yet. `ael coverage --config stack.json` prints the
  table of base instants without reading a pixel: run it first.
- `canvas`: `"union"` (default) or `"reference"`; no inferred crop or new field choice.
- `taper_start`: begin saturation taper at this fraction of the linear ceiling (.8).
- `handover`: how an exposure gives way to the next shorter one across its taper.
  `"exposure"` (default): the weight stays proportional to the exposure time and
  fades with the taper, so a frame eight times longer keeps most of the stack until
  the last tenth of its range and the grain changes there within a few pixels.
  `"gradual"` (1.4.1): the taper adds to the frame's variance, as much as one frame
  of the next shorter exposure has at the middle of the taper, so the shorter one
  takes over across the whole taper. Filters that normalise by the local noise
  (WOW, ACHF) draw a sudden change of grain as a contour along the isophotes.
  `"exposure"` also changes the light there: if the frames of one exposure are 2 %
  off the others, the stack keeps a fold of about 0.2 % along that isophote, and the
  detail filters draw it as a line all around the Sun. `ael stack` warns of it by
  itself (see "Seams" below). The template and both connectors use `"gradual"`.
- `moon_guard_px`, `limb_fade_px`: exclusion and ramp outside each Moon
  (2 and 4 native pixels by default). These are data-dependent recipe choices: **choose the guard from the
  measured blur of your limb**, not from the default (see "The limb margin" below). With `"entry": "share"` the ramp
  is the length along which a frame's share rises, also from the border of its sensor: use 12.
- `entry`: how a frame comes in from its own borders (its limb plus the guard, the edge of its sensor, its burnt
  pixels). `"weight"` (default, the only one up to 1.5.0): its weight rises along `limb_fade_px`, from its limb
  only. That is enough when every frame has about the same exposure. With a ladder of exposures it is not, however
  long the ramp: a frame of 1/8 s that comes in where only bursts of 1/3200 s were weighs hundreds of times more
  than all of them, so it takes the pixel over in a fraction of a pixel, and the stack keeps a fold there. A frame
  also ends at once at the border of its sensor, which matters as soon as the mount drifts. `"share"`: where some
  frame is coming in, the **share** of each frame is decided once all the frames are known. Every level of entry,
  from 0 to 1, is split among the frames that have reached it in proportion to their weights
  (`ael.stack.entry_shares`): a frame that comes in where others are settled gets its level times the share it
  would have, however heavy it is, and where all come in together the weights are those of `"weight"`, the ones of
  least noise. Beside the limb the level of a frame is its ramp as a fraction of the ramp of the frame farthest
  in. Each frame also steps back from its own burnt pixels along `limb_fade_px`, in space. It keeps the
  pixels where some frame is coming in, of every frame, in memory (0.7 GiB for 67 frames of 32 megapixels; it
  stops above 6 GiB), and is not available with two bands. The template and both RAW connectors select `"share"`. Each pass also keeps one bit per sample for comparing identical pixels.
- `edges` (with `"entry": "share"`): what happens at the edges of the sensors, which end elsewhere in every frame
  as soon as the mount drifts. `"common"` (default): the stack has data only where the sensor of **every** frame
  has it. All the frames end together, none comes in alone, and nothing is left to draw; a ring as wide as the
  frames drifted is left without data (18 to 21 px on the frames of 2026: 1.4 % of the canvas; the receipt says how
  many pixels, `parameters.entry`). It stops if that keeps less than 90 % of what the frames cover: a frame that
  points elsewhere is not a drift. `"own"`: every frame comes in from its own edges, by its own ramp whatever the
  others do, and the frame that reaches farthest out on each side holds the rest (`ael.stack.edge_levels`). The
  picture keeps that ring, and along a straight border nothing is drawn; but where the frames that reach farthest
  on two sides are not the same (two of the four corners, when the drift is oblique) the border of the data is a
  staircase of frame corners, and a short line stays there (2 lines of 33 px on the frames of 2026).
- `match_frames` (default `false`): frames never agree exactly about the same place (the transparency and the
  brightness of the sky change during the totality, an exposure time is a little off). With `true` the stack is
  made twice: a first pass measures every frame against the stack of all in cells of 16 px, where the frame is
  fully in and holds 100 DN or more, and the second divides each frame by that ratio, smoothed over 48 px
  (`ael.stack.frame_fields`). Nothing is added and no value moves from one place to another. A frame with fewer
  than 50 such cells (the short exposures of the contacts) gets one scale instead, from its cells of 15 DN or
  more; one with neither is left as it is, and the seams verdict then keeps what the frames disagreed by before
  the match. The receipt says which frames went each way (`parameters.match_frames`). It takes twice the time and
  is not available with two bands. A matched stack is not for measuring the sky or the outer corona: the match
  follows the sky of each frame. The template uses it.
- `inner_limit_core` (optional): the map of what is not corona, for the second verdict of the seams check (see
  "Seams" below): the `inner_limit_core.npy` that `ael filters` wrote for an earlier stack of the same canvas.
  Without it the map is made from the stack itself.
- `limb_loss` (optional): the light that a frame's blurred limb takes, declared so that `ael coverage` and
  `ael stack` check the guard against it. `{"measured": [[distance_px, fraction lost], ...]}` from your frames,
  or `{"psf_sigma_px": sigma}` for a Gaussian blur (a lower bound). It changes no pixel.
- `seams` (default `true`): follow the weights of the stack and say whether they change frames abruptly anywhere
  (see "Seams" below). `false` turns the check off; the verdict is then NOT JUDGED, which is not a pass.
- `frame_mismatch`: the most that two frames disagree about the same pixel, as a fraction of the light. The fold
  that the check predicts is this number times what the weights do. The stack
  measures it (`parameters.frame_mismatch`, and a line `frames: where they overlap they disagree by … %`): per cell
  of 16 px between 1.15 and 2.5 solar radii, the gap between the 5th and the 95th percentile of the ratios of the
  frames to the stack; then the median over the cells. The check uses that, and never less than 0.02, which is
  what is assumed when nothing can be measured. Declare a value only if you measured it better; do not lower it
  to obtain a pass.
- `hot_pixels`: optional `{ "enabled": true, "dithered": true, "threshold": 6,
  "persistence": .8, "read_noise_dn": 3, "gain_e_per_dn": 1 }`. Only enable for
  at least three dithered frames. Signed persistent residuals are normalised by
  local noise; a fixed star in an undithered sequence cannot be distinguished.
  With `"by_exposure": true` the frames of each exposure (three or more) are searched
  on their own and a pixel found in any group leaves every frame.
- `defects`: optional path to a boolean map of one colour plane (half the native size
  for a Bayer sensor), the same for every frame: sensor defects such as dust shadows
  found elsewhere. Their pixels leave every frame and are never replaced.
- `band_sigma_px`: 0 for the ordinary exposure-weighted stack; positive (e.g. 3)
  for two bands. Fine detail uses exposure weights, coarse structure uses an
  approximate inverse photon/read/cirrus variance. The split is a Gaussian low
  pass and its complementary residual, not an extra sharpening filter.
- `gain_e_per_dn`, `read_noise_dn`: measured sensor noise parameters for two bands.
- `clouds: true`: refuses a scalar-only recipe. Supply frozen **spatial** transmission
  maps, background corrections and cirrus RMS for every frame and enable two bands.
  AEL does not fit those maps or claim an automatic cirrus correction. For controls
  that change the saturation ceiling, keep the maps frozen. Independent witnesses
  must fit their corrections independently, not against a shared total stack.

Outputs: `linear.npy` and float32 `linear.tif` (DN/s sensor RGB); `valid.npy`;
`support.npy` (sum of usable interpolation support, without exposure/limb taper);
`coverage.npy` (geometric sensor coverage, independent of saturation);
`weight.npy`; `alpha.npy`; shifted `geometry.json`; and a hashed `receipt.json`.
With more than one frame, also `effective_frames.npy` (how many frames make each pixel) and
`seams.png` (the fold that the weights would draw; white is the level that shows as a line).
There is no formal uncertainty map: the two-band variance is a weighting model,
not a propagated absolute-photometry uncertainty budget.

### Seams: the line a stack draws where it changes its frames

Frames never agree exactly. Where the share of each frame in a pixel changes within a pixel or two along a curve,
the stack keeps a fold of a few tenths of a percent that the detail filters draw as a fine line. `ael stack`
follows its own weights and prints the verdict, which is also returned under `seams` and written to the receipt
(`parameters.seams`, gate `no_seam_from_the_weights`):

```
seams: WARN · for frames that disagree by 2 % the weights make a fold of at most 0.240 % of the light across 1 px (FAIL: 0.3 % or more along 30 px; WARN: 0.1 % or more along 30 px)
  WARN · fold · up to 0.240 % across 1 px, 1401.5 px long, 39.5 px outside the limb at 358 deg · shown by "exposure 0.008 s"
  -> Where one exposure takes over from the next within a pixel or two (the lines shown by an "exposure" probe): set stack.handover to "gradual" and stack again.
```

PASS: go on. WARN: change the recipe as the message says and stack again, or go on and look at that place in the
strongest filter layer. FAIL: do not filter that stack. NOT JUDGED (one frame, or the check turned off): not a
pass. The stack is written in every case; the verdict does not stop the command, which exits with 0: read the
`seams:` lines or `parameters.seams.verdict` and `parameters.seams.corona.verdict` in the receipt.

A second line, `seams, corona only:`, is the same verdict without what is not corona: the limb and its rim, the
chromosphere, prominences and beads, as the inner limit finds them (`ael.zones.inner_zones`, on this stack or
from `stack.inner_limit_core`). There the light does change from one frame to the next, a seam is not a fault of
the weights alone, and the detail filters do not act. **The corona verdict is the one that decides whether to
filter**; the first one stays as it was, and the lines it lists outside the corona are told to the user
(`parameters.seams.corona`, gate `no_seam_in_the_corona`). Both verdicts are WARN at best when corona beside the
Moon was filled (`"empty_pixels": "fill"`): the border of that patch is not followed.

`ael seams` looks for the effect on any image or layer: it unrolls the surroundings of the Moon and measures the
fold along the radius, arc by arc, all around. It judges a **change**: give it the same image from the previous
version or from another recipe (`--against`) and it fails on the lines that the change introduced and lists the
ones it removed. Alone it only lists `CANDIDATES`, because real structure beside the limb (the chromosphere, a
prominence, a star) reads like a seam or far more. On a filter layer or the saved picture (`--levels`), and on any
real image, give it an arc that you accept by eye (`--reference-arc FROM TO`, degrees clockwise from the top): it
warns above the largest fold of that arc and fails above twice it. `--exclude-arc` and `--protect` leave out what
is not corona; `--arc-deg 2 --min-arc-deg 1.5` looks for lines shorter than 30 px. A layer that was not computed
again from the new stack is judged with the picture that has it on as `--input` and the one that has it off as
`--against`. It exits with 0 (PASS, WARN or CANDIDATES), 1 (FAIL) or 2 (NOT JUDGED). What it sees, what it does
not, what was measured and what never to do: [`SEAMS.md`](SEAMS.md).

### The limb margin: `moon_guard_px`

**What happens.** Each frame enters the stack from `moon_guard_px` of its own limb, and its weight rises over the
next `limb_fade_px`. What the frame shows there is taken as it is: the stack does not divide out the light that
the frame's own limb takes. The Moon's edge is blurred by the optics and the air, so the dark disc takes light
from the corona beside it. On one telescope, measured with its own frames, with a blur of sigma about 1.45 px,
the limb took 9 % of the light at 2 px, 3 % at 3 px and 1 % at 4 px. A Gaussian blur of that sigma would take
8 %, 2 % and 0.3 %. The measured loss falls more slowly, so measure it; do not work it out from the sigma alone.

One frame's loss is a shallow groove along its own limb. Where several frames have their limb at almost the same
place, their grooves add up. This happens with frames taken a few seconds apart, and on the two sides of the
limb across the Moon's motion, where each limb slides along the last one. The corona just outside the guard is
then darker by the loss at the guard. A detail filter (WOW, ACHF, any high-pass) draws that step as a line
parallel to the limb. With the default guard of 2 px, that telescope's step was 9 %.

**What to do.** One of these two:

1. **Choose the guard from the measured loss.** Set `moon_guard_px` where the limb takes less than half a
   percent of the light (0.5 %). On that telescope this is about 4.7 px, a little beyond its last measured
   point.
2. **Divide each frame by the loss of its own limb** before stacking. This needs each frame's limb to a fifth of
   a pixel, per colour, lunar relief included (see `"fill"` above). The library does not do this yet.

A wider guard costs data. With a base Moon at the first or the last instant, the band without clean data beside
it widens with the guard. Run `ael coverage` again after changing it. The defaults (2 and 4 px) stay as they were,
so that published recipes give the same stack; they are not a recommendation for your telescope.

**Measuring the loss with your own photos.** The Moon moves during totality. A pixel that one frame shows near its
limb, a frame taken some seconds earlier or later shows far from its own limb, without loss. The ratio of the two
is the loss.

1. Pick two frames of the same exposure, with the inner corona well exposed and not saturated, taken far enough
   apart that the Moon moved at least 10 px between them.
2. Stack each one alone onto the same canvas: a recipe with that frame only, `"canvas": "reference"`,
   `"moon_guard_px": 0` and `"base_instant": {"frame": 0}`. Each output's `geometry.json` holds that frame's
   Moon on the canvas. Use the same `moon_xy` and `moon_radius_px` as in the full recipe: an error in the limb
   position is part of the loss that the stack will see.
3. Call `ael.stack.limb_loss_profile(near, clean, near_moon, clean_moon, keep=mask)` with the two `linear.npy`
   files and the two Moons as `(x, y, radius)`. It uses only the pixels that the clean frame shows at least 8 px
   from its own limb. It returns `measured`: the fraction lost every 0.5 px from the near frame's limb, normalised
   where both frames are clean (8–12 px). With `keep`, use only pure corona: leave out prominences, and the
   chromosphere near second and third contact, which the Moon covers or uncovers between the two frames.
4. Measure several arcs around the limb, and pairs at the start and the end of totality. Keep the largest loss.
5. Write it in the recipe: `"limb_loss": {"measured": [[0.25, 0.41], [1.25, 0.22], ...]}`. If you only know the
   blur of a star, `"limb_loss": {"psf_sigma_px": 1.45}` is a Gaussian edge: a lower bound.

With `limb_loss` declared, `ael coverage` and `ael stack` report `limb_margin`: the loss at the guard, and the
smallest guard where the loss is below 0.5 % (rounded up to 0.1 px). Between measured points the loss is
interpolated. Beyond the last point it goes on with the decay of the last two points, which falls more slowly
than a Gaussian tail, and the report says `extrapolated`. When the guard is smaller, both commands print a
warning, and the stack receipt has the gate `moon_guard_beyond_declared_limb_loss: false`. The warning does not
stop the stack and changes no pixel. Without `limb_loss`, the report says that the guard was not checked.

## Extinction recipe (optional)

With a low Sun the air mass changes across the field and the corona carries a dipole of
atmospheric origin (in 2026, about ±9 % at 1.5 R☉ and ±23 % at 4 R☉ around the Sun's own
line of sight). `ael extinction` corrects it on the **linear stack, after subtracting the
sky**: `(I − sky)·10^(0.4·k·(X − x_ref))`. Run it between `stack` and `filters`, and rebuild
every filter layer from its output; a correction applied to a finished image is a patch.
See `examples/extinction_config_template.json`.

| Key | Meaning |
| --- | --- |
| `input`, `geometry`, `valid` | The linear stack, its geometry (with `arcsec_per_px` and `north_deg` when the air mass is computed) and its valid mask |
| `sky` | Exactly one of `{"fit": {"r_min_rsun": 8, "order": 1}}` (robust polynomial per channel, far from the Sun), `{"array": "sky.npy"}`, or `{"value": number or one per channel}` (0 if already subtracted) |
| `airmass` | `{"site": {...}, "time_utc": "..."}` (astropy), or `{"sun_altitude_deg": h, "zenith_pa_deg": q}` / `{"sun_altitude_deg": h, "zenith_image_deg": a}`, or `{"array": "airmass.npy"}`. Optional `north_px`/`east_px` (image pixels per arcsecond towards north and east, from a plate solution) or `arcsec_per_px` |
| `site` | `lat_deg`, `lon_deg` (east positive), `height_m`, `pressure_hpa` (null: standard atmosphere at that height), `temperature_c`, `relative_humidity`, `wavelength_um` |
| `k` | Extinction coefficient in mag per air mass: one value (achromatic) or one per channel. **Measured, never assumed** |
| `x_ref` | Reference air mass: a number (e.g. where the photometric zero point was evaluated) or `"sun"` |
| `keep_sky` | Also write `corrected_with_sky.npy`: the corrected corona plus the same sky model, for `ael filters` |

The top-level keys `sky`, `airmass`, `k` and `x_ref` are required and have no default.
Sub-keys that do default (`sky.fit.order` = 1; the site's height 0 m, standard-atmosphere
pressure, 10 °C, 0 % humidity and 0.55 µm) are recorded in the receipt; give measured values
where you have them. A sky array may be (H, W) or (H, W, C); a sky value is one number or one
per channel. Every input is checked and every output computed before the output directory is
created, and an existing directory is refused. Outputs: `corrected_net.npy` (sky-subtracted, NaN outside data), optionally
`corrected_with_sky.npy`, `airmass.npy`, `factor.npy`, `sky.npy` and a hashed `receipt.json`
with the air-mass and factor ranges, the factor at 1.5–4 R☉ and the sky-fit details.
Pixels whose line of sight is below the horizon have no air mass and stay NaN.

Conventions: `zenith_pa_deg` is measured on the sky from celestial north through east
(`ael.extinction.solar_horizontal` gives it, with ICRS north); `zenith_image_deg` on the
image, clockwise from up. The image is treated as a gnomonic projection of the apparent sky
centred on the Sun; with a plate solution fitted on stars (`airmass_map_from_wcs`), pixels
map to true positions and refraction is applied point by point. The two routes differ by
the differential refraction (about 0.8 % of the vertical offset at 9° altitude).

Measuring `k`: `ael.extinction.dimming_k` on pairs of registered frames with the same
exposure and ISO, far apart in time. It refuses air-mass differences below 0.02. Quote the
scatter between pairs, not the fit error. It reads any change of transparency as extinction.

Sky and extinction are degenerate. Fit the sky where the corona is negligible; check the
result against a reference without atmosphere with `ring_dipole`, `k_nulling_dipole` and
the gate `k_consistency` (one `k` for every ring, no radial trend). A pass is consistency,
not a measurement of `k`, and says nothing about the absolute level: estimate the corona
left in the sky region by passing a corona model through the same sky fit, and declare it.
See `docs/FIELD_LESSONS.md`.

## Filters recipe

**Since 1.5.0 the filters keep off what is not corona.** With the Moon in the geometry, `ael filters` measures one map
of the inner limit (lunar limb and its white rim, chromosphere, prominences, beads), takes that core out of every
filter's support, takes the hydrogen light out of the filters' input, and uses operators that lean less on the edges
of the data. It writes `inner_limit_map.png` (look at it, enlarged) and a verdict, `gates.verdict`: `PASS`, `WARN`,
`FAIL` (a layer that fails the inner-limit gate is written switched off) or `NOT JUDGED` (no map: the geometry has no
Moon, the map could not be measured, or the recipe switched it off). Three optional keys: `"inner_limit"` (`"auto"`, `true`, `false`), `"edges"` (`"unbiased"`, `"classic"`) and
`"gates"` (`"enforce"`, `"report"`); `"inner_limit": false` with `"edges": "classic"` gives the layers of 1.4.2,
except the NRGF (`nrgf`, `nrgf_log`), whose chain over cut annuli is anchored on the whole ones with either value, a correction to the chain of 1.4.2. With the map, no layer carries detail in the core: Overlay and whole-view layers
(such as `swap`) are transparent there, and a Multiply layer carries only its level. How
to read the verdict, what each key does and what was measured: [`INNER_LIMIT.md`](INNER_LIMIT.md).

See `examples/filters_config_template.json`. Input must be linear. Supply the
stack's geometry, valid mask, **geometric** coverage and base alpha. Optional
`exclude` masks remove stars or known defects from the filter **input**, never
fill their pixels. `min_coverage` is a threshold on geometric coverage; never feed
an unsaturated-frame count into it.

`white_balance` contains three linear ratios. `camera_to_linear_rgb` is an optional
3x3 colour matrix applied after those ratios. Default identity leaves sensor colour;
it must not be called calibrated sRGB. Optional `icc` embeds a matching profile in
the PSB. `display.scale` (positive luminance scale in input units) and `display.asinh`
(positive, default 10) declare the display stretch. `display.highlight_ceiling` is positive and at most `1 - 1/65535`,
default .9, retaining at least one 16-bit code of headroom. After the per-channel asinh, a shared factor maps the RGB maximum `m` to
`ceiling * (1-exp(-m/ceiling))`. This prevents positive hard clipping while preserving
the asinh RGB ratios. It never changes the linear input. The receipt records effective
parameters, negative RGB counts, clipping checks and the separate linear-reference scale.
This changes the 1.2.0 display recipe: compare full canvases before adopting it for an existing image.

The default visible layers are NRGF (Multiply, .39), the edge-aware WOW (Overlay, .37) and isotropic ACHF
04 (Overlay, .08). Since 1.3.5 the default WOW is `wow_edge_aware` (`ael.filterbank.wow_edge_aware`: the
operator of the author's own WOW layer, B3 scales smoothed over symmetric observed pairs with range
weights taken from a guide, eight scales on linear input; called `wow_bilateral` up to 1.3.4, a name
still accepted). The plain WOW of 1.3.4, `wow` (`ael.filterbank.wow_measured`: the noise of scales 1–3
measured beyond 6 R☉, coarser scales extrapolated; rings of the radial curve removed along circles around
the Sun; symmetric pairs at the edges of the data), is optional; a recipe that lists it without
`wow_edge_aware` keeps it visible. With 20 000 observed pixels or fewer beyond 6 R☉ (long focal lengths),
or nothing left to measure there, the plain WOW falls back to white-noise factors and its parameters say
`"white noise"`. The ACHF layers are shown with a level and a spread per ring; `"achf_display": "global"`
keeps the single whole-image spread of 1.3.3. **Recommendation** (the author's, from his 2026 image; it
agrees with Auchère et al. 2023, who found that the edge-aware variant gives better results with spikes
or edges): where the corona data reach the lunar limb, use the edge-aware WOW, because the plain WOW
draws concentric rings and a band of weaker texture there. If you prefer the plain WOW further out, where
it keeps faint fine detail more faithfully, use both layers and blend them with a feathered mask: the
edge-aware WOW next to the limb, over at least the first 0.5 R☉ (in the author's image the rings of the
plain WOW reach about 200 px from the edge of the data, 0.45 R☉), the plain WOW beyond, and a feather of
several tenths of R☉, so that the change of texture leaves no radial frontier. Blend them as two layers
with masks in Photoshop, never inside one layer. This blend has not been measured yet.
`ael.gates.fine_detail_fidelity` checks a layer against two independent stacks. The opacities are
starting points (`ael.develop.DEFAULT_OPACITY`).
Override `visible` and `opacities`, or request `"filters": "all"` for sixteen layers:

| Family | Identifiers |
| --- | --- |
| Radial normalisation | `nrgf`, `nrgf_log` |
| Radial histogram equalisation | `rhef`, `rhef_upsilon`, `rhef_local60`, `rhef_local30` (since 1.3.2, any of them with `make_filter(..., upsilon_curve=(low, high))` from Python; the command does not take it) |
| Angular high-pass | `achf_angular`, `achf_angular4`, `achf_angular8` |
| Isotropic multi-scale high-pass | `achf_iso_01`, `achf_iso_04`, `achf_iso_05`, `achf_iso_06` |
| Local/wavelet normalisation | `mgn`, `wow`, `wow_edge_aware` |

Outside `"all"`, a recipe can list extra layers by name: the structure layers of 1.4.1 (`hessian_ridge`,
`steerable_g2`, `mmt`, `noise_gate`, `coherence_diffusion`; [`STRUCTURE_FILTERS.md`](STRUCTURE_FILTERS.md)) and, since
1.4.2, `nafe`, `swap`, `larson_sekanina_1` and `larson_sekanina_0.4`
([`NAFE_SWAP_LARSON_SEKANINA.md`](NAFE_SWAP_LARSON_SEKANINA.md)), and since 1.5.0 `fnrgf`, the Fourier
normalising-radial-graded filter of Druckmüllerová, Morgan & Habbal (2011), a Multiply layer named `01 FNRGF` (`01b FNRGF` next to an NRGF, which is then `01a NRGF`): the
mean and the spread of each annulus as a Fourier series of order 6 in the angle, with the annuli that the Moon cuts
measured in chain from the whole ones (it needs at least one whole annulus around the Sun). They come hidden unless `visible` names them; when a
recipe lists a Larson–Sekanina layer, the prominences found by their colour leave that layer's input (with a mono input
none is found).

These are portable parameterisations, **not a byte-identical reproduction** of the
historical sixteen-layer project. In particular `nrgf_log` uses only measured log
luminance rather than extrapolating the historical inward radial statistics; local
RHEF interpolates measured log-intensity quantile functions in radius and angle before inversion; bilateral WOW has paired observed taps and a
noise floor. The general recipes do not include the historical per-image resolution
map or hand-made layer finishing. Ordit/Trama need independent registered witnesses
and are not included in this single-stack command.

NRGF (since 1.3.2) measures each annulus about a continuous profile: a node at the mean
radius of the annulus' pixels with the local slope and curvature removed, a local cubic
Hermite curve between nodes, and the spread interpolated without overshoot; see
`docs/VALIDATION_1.3.2.md`. RHEF uses 257 quantiles per populated radial/sector cell, with
constant distributions at .5 and no output outside positive observed data. Sparse
annuli do not become valid by borrowing a neighbouring cell. These statistical
interpolations do not smooth the image. See `docs/FIELD_LESSONS.md` for the ring
negative controls, injection limits and the rejected alternative.

Before isotropic filtering, a **smooth cubic spline in ln radius** is fitted to log
luminance and subtracted. This prevents the one-sided lunar-edge kernel from turning
the radial brightness slope into a false ring or a dipole when the Moon is off-centre.
Ring medians are fit observations, not a staircase subtracted from the image.
Multiply layers use the **same geometric alpha ramp as the base** on observed data,
preventing the earlier disappearance of darkening from making a bright rim.

Outputs: float layers with NaN outside observed data, their alpha arrays, a full
canvas preview, display TIFF, and a receipt of actual operator/display parameters.
`photoshop: true` adds a new layered 16-bit `corona.psb` and pixel-by-pixel verification.
Its layers take the names of the author's own files (since 1.3.5): the number is the family, in the order of his
stack (00 for the display base, then 01 NRGF, 02 RHEF, 03 MGN, 04 ACHF and 05 WOW; the extra layers take 09 NAFE,
10–14 for the structure layers, 15 Larson–Sekanina and 16 SWAP), a letter tells the variants of
one family apart from the bottom up, and the name ends with the parameter that distinguishes the layer
(`02c RHEF local 60°`, `05b WOW edge-aware`). The layers keep the order of the recipe. The receipt keeps the code
name of every layer (`parameters.layers[].name`, with the Photoshop name in `.layer`), and so do the file names of
the arrays; `ael.develop.layer_names` returns the names.
The hidden linear-reference layer has its own recorded scale, with the positive
observed maximum at .98. Negative colour-matrix values are clipped only for 16-bit
representation; the signed float input remains the HDR authority. The application is **never opened automatically**. The
receipt distinguishes file roundtrip from a native Photoshop check.

No lunar texture, saturated corona or stars are invented. A missing region remains
empty/black in the preview. Review the full field and the limb at native resolution
before choosing the presentation. A passing software test is not independent
scientific validation of an image or a guarantee of no artefacts.

Field guidance on astromodified colour, exposure metadata, earthshine candidates and
partial dust-response estimates is in `docs/FIELD_LESSONS.md`. AEL does not infer
a universal white balance or automatically remove dust or recover lunar relief.

For a preferred existing Photoshop edit with independently adjustable filters, see
the [existing-edit case study](EXISTING_EDIT_CASE_STUDY.md). It separates appearance,
measured registration and native-save integrity. Its image-specific settings are
not additions to the default linear recipe.
