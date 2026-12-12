# Seams: the lines a stack draws where it changes its frames

*What a seam is, the check that `ael stack` makes by itself, the command that judges a change between two versions
of an image, how to read both verdicts, what never to do, what was measured and what is not solved. Everything here was
found on one image — the total solar eclipse of 12 August 2026, 440 px per solar radius, 76 frames during which the
Moon moves 28.5 px — where the author marked every line by eye, version after version; and, for the recipe of the
stack, on a second reduction of the same frames made from zero with this library alone.*

## The problem, in five sentences

A stack is a weighted mean of frames that never agree exactly: by a percent or two at best, and by 6 % on the
frames of that eclipse before they were matched to one another (sky, transparency, an exposure time, a black
level, the light each frame loses beside its own limb). Where every frame
keeps its share of the weight, the disagreement is a smooth tint and nobody sees it. Where the shares change
within a pixel or two along a curve, the stack keeps a **fold** along that curve: 0.2 to 0.7 % of the light on
that image. The linear stack and the display base look clean. The detail filters equalise local contrast, so they
draw the fold as a fine line, as bright as the real detail of the corona and parallel to whatever made it.

That curve is a **seam**. Two things are needed at once: frames that disagree, and shares that change abruptly.

## Why it kept coming back

On that image the line beside the limb came back in eight successive versions. Each cure was reasonable and each
one moved the line:

- The recipe for the first pixels beside the Moon used rules such as "where at least so many frames are clean,
  use only the clean ones" and "the longest exposure only from 6 px". Every rule was a threshold, and the line
  was found where the threshold was: 2–3 px from the limb, then 11 px, then 13–17 px, then 10 px.
- The fold cannot be seen where one looks first. It is in the linear stack; the eye meets it only after the
  strongest filter, so the filter was blamed, and masked or softened there.
- Each check looked where the previous line had been. The next line was somewhere else.
- A blend between two recipes, made across a range of distances to hide a cut, was a new change of shares along a
  curve: a new fold of 0.26 %.
- One version cured the stack and still showed two lines: a finishing layer made on the *older* stack let that
  stack's seams through its mask. Cutting the layer back removed them, and the new edge of the mask became a fold
  of its own. A second reader found it: the author's control was blind exactly at the contour.

What removed the lines was not a better threshold. It was a recipe without any: one continuous curve per frame for
the distance to its own limb, another for the approach to saturation. The number of frames that make each pixel
stopped jumping (7.7, 4.2, 7.0 across one of the old seams; 8.9, 11.5, 12.4 after), the fold there fell from 0.47 %
to 0.08 % — the level of the side the author had never marked — and the lines marked 10 px from the limb fell in
the seven places where they were measured. It did not end everything: see "What is not solved".

## What the library does

Three settings of the stack recipe keep it from drawing these lines. The template has the three, and
[`DEVELOP.md`](DEVELOP.md) says what each one does:

- **`"handover": "gradual"`**. Along an isophote, an exposure gives way to the next shorter one across the whole of
  its taper, not in its last tenth.
- **`"entry": "share"`** (with `"limb_fade_px": 12`). Beside its own limb, at the border of its sensor and around
  its burnt pixels, a frame comes in by its **share** of the pixel, not by its weight. A ramp of the weight is
  enough only when every frame has about the same exposure. In a real totality there are bursts of 1/3200 s at
  the contacts and exposures hundreds of times longer in between: a long one that comes in where only short ones
  were weighs more than all of them together, so it takes the pixel over in a fraction of a pixel however long
  the ramp is. By shares, each level of entry is split among the frames that have reached it in proportion to
  their weights: a frame that comes in where the others are settled gets its level times the share it would
  have, and where all the frames come in together the weights are the usual ones, those of the least noise. At
  the edges of the sensors, which end elsewhere in every frame as soon as the mount drifts, all the frames end
  together: the stack has data only where every frame has it, and a ring as wide as the drift is left without
  data (`"edges": "common"`, the default; `"own"` keeps the ring, and two corners then keep a short line).
- **`"match_frames": true`**. The frames are first matched to the stack of all of them, at a scale of 48 px, so
  that they have less to disagree about. A seam needs two things, and this takes away most of the other one, as
  far as each frame has light enough to be measured.

Then the library checks, and says:

1. **`ael stack` follows its own weights** (`ael.seams.Provenance`). While stacking, with the very weights of the
   stack, it stacks a few *labels* instead of the pixels: each frame is given a brightness error — growing with
   time, one exposure against the others, at random — and the result is the picture the recipe would make of a
   perfectly smooth scene. Any structure in it is made by the recipe, not by the corona. For a per-frame
   brightness error this is exact: the relative error of the linear stack *is* that picture times the error (the
   tests check it on a real stack). The verdict is printed, returned and written to the receipt, with two maps to
   look at: `effective_frames.npy` (how many frames make each pixel) and `seams.png` (the predicted fold).
   It is printed twice: for everything, and for the **corona only**, without the limb, the chromosphere, the
   prominences and the beads that the inner limit finds (`ael.zones.inner_zones`). There the light does change
   from one frame to the next, and the detail filters do not act. Before both, the stack says how much its frames
   disagree, measured on them, and the verdict uses that figure whenever it is above the 2 % assumed.
2. **`ael seams` looks for the effect** on any image or filter layer (`ael.seams.limb_folds`): it unrolls the
   surroundings of the Moon and measures the fold along the radius, arc by arc, all around and at every distance,
   so that a line is found wherever it is and not only where the last one was. **It judges a change, not an
   image.** A real image is full of real lines along the limb — the chromosphere, a prominence, a star, the rim of
   the disc — that read like a seam, often a hundred times stronger. Given the same image made by another recipe
   or in the previous version (`--against`), what both share cancels exactly and what is left is what the change
   did: the lines it introduced fail, the lines it removed are listed. Alone, the command only lists candidates.
3. **`ael.seams.share_turnover`** is an upper bound for small cases where every weight map can be kept: no
   per-frame errors can make a larger fold, in any direction. It is reached where all the shares bend across the
   same curve, which is what a seam is.

## The commands

```bash
python -m ael stack --config stack.json --out stack/
#   seams: PASS | WARN | FAIL | NOT JUDGED, the lines and what to change   (also in stack/receipt.json)
python -m ael seams --input new/linear.npy --against old/linear.npy --geometry new/geometry.json --valid new/valid.npy \
       --reference-arc 40 175 --out seams_linear/
#   what a change of recipe did along the limb: FAIL | WARN | PASS on the lines it introduced; the removed ones are listed
python -m ael seams --input new_layer.npy --against old_layer.npy --geometry new/geometry.json --levels \
       --reference-arc 40 175 --exclude-arc 228 312 --out seams_layer/
#   the same on the strongest filter layer or on the saved picture (display levels)
python -m ael seams --input stack/linear.npy --geometry stack/geometry.json --valid stack/valid.npy --out seams_alone/
#   one image alone: CANDIDATES, the places to look at; not a verdict
```

`--reference-arc FROM TO` is an arc that the user accepts by eye: a stretch of the limb where the user, looking at
the picture, sees no line. Ask for it; do not choose it yourself. At each distance from the limb the warning is
above the largest fold of that arc and the failure above twice it; with `--against`, the arc is read on the other
version. Without it, linear light is judged with the fixed levels below, which are stricter than the eye in the
first pixels beside the disc. A filter layer or a saved picture (`--levels`) has no fixed levels: without
`--reference-arc`, or `--fail` and `--warn`, the result is NOT JUDGED. If the user has not looked at the picture
yet, show it and ask which side of the limb looks right. `--exclude-arc` leaves an arc out and `--protect map.npy`
leaves out what is not corona. The fold is averaged over 6° of limb and a line must be 4° long: `--arc-deg 2
--min-arc-deg 1.5` looks for shorter lines and reads more noise, so run both. Angles are degrees clockwise from
the top of the image.

On real data the accepted arc often starts a fraction of a pixel farther out than some other stretch of the limb.
A distance where the arc has no data, within 1 px of one where it has, is judged against the threshold of that
nearest distance (never one closer in than `--from-px`). The printed line then ends with `N of them against the
threshold of the nearest distance`, and the JSON has the count in `samples_on_borrowed_threshold`: say it with
the verdict. Farther than 1 px from any distance with a reference there is no threshold, and the result is NOT
JUDGED.

`ael seams` exits with 0 (PASS, WARN or CANDIDATES), 1 (FAIL) or 2 (NOT JUDGED). `ael stack` exits with 0 whenever
it made the stack, whatever the verdict: read its two `seams` lines, or `parameters.seams.verdict` and
`parameters.seams.corona.verdict` in `receipt.json`.
`limb_folds.png` is the fold across 1 px, unrolled: the angle runs from left (0°, the top of the image) to right,
clockwise, and the distance from the limb grows downwards, from the first judged pixel to the last. Two keys of
the stack recipe: `"frame_mismatch"` (0.02) and `"seams"` (`true`; `false` turns the check off — it costs one float32 map of
the canvas per label, about seven for a ladder of five exposures).

## Shared sensor edges in 1.6.1

With `"entry": "share"` and `"edges": "common"`, interpolation can lose neighbours at a
sensor boundary. In earlier releases that loss could change the relative weight of a frame
even on a uniform scene. AEL still requires at least half the geometric footprint of each
plane and at least half the absolute valid support of each colour. For the final weight,
each plane's valid support is divided by its available geometric support. The two green
fractions are averaged, then the least supported colour sets one weight for all colours.
Bad and saturated samples stay out. The gain fit and the support and coverage maps keep
their original absolute support. The optional fill beside the Moon is unchanged.

Weights and linear values at partial footprints can differ from previous releases.
A partial footprint can have more noise. The normalized fraction measures validity,
not inverse variance. Stacks using individual frame edges or weight entry are unchanged.
The seam thresholds are unchanged. A failed corona check still stops both RAW connectors.
When a failing peak is recorded, the connectors report its zero-based position and, with
the canvas dimensions, its distance to the nearest image edge. A peak in the second row
can reflect a change in the first. Distance alone does not establish a cause.

## How to read the verdict

### Of `ael stack` (the cause: its own weights)

| Verdict | What it means | What to do |
|---|---|---|
| **PASS** | No tested pattern of disagreement makes a line: the predicted fold across 1 px stays under 0.1 % of the light along every curve | Go on. It is not "no seam": see the limits below |
| **WARN** | A line of 0.1 to 0.3 %; or the number of frames changes by half or more between neighbouring pixels (the grain changes there) | Change the recipe as the message says and stack again. If you go on, look at that place in the strongest filter layer and tell the user |
| **FAIL** | A line of 0.3 % or more: the level the author marked by eye | **Do not filter this stack.** Change the recipe and stack again |
| **NOT JUDGED** | One frame, no pixel to judge, or the check turned off | This is not a pass. Say that seams were not checked |

Each line says how strong (its peak), how long (the diagonal of the box that holds it, not the length along the
curve), where (px outside the limb and degrees around the Moon) and which label shows it:

- `"exposure 0.008 s"`: the frames of that exposure take over, or give way, within a pixel or two. It runs along
  an isophote, where that exposure nears saturation. **Cure:** `"handover": "gradual"`.
- `"time"`, `"random 1"` or `"exposures … to … s"` close to the Moon, or along the border of the picture (a ladder
  of more than eight exposures is tried in groups of neighbouring ones, and the label gives the range of the
  group): frames come in too abruptly beside their own limb, or end at once at the edge of their sensor.
  **Cure:** `"entry": "share"` with `"limb_fade_px": 12`. A wider `"limb_fade_px"` alone cures it only when every
  frame has about the same exposure: on the frames of 2026, with ramps of 4, 12 and 24 px, the fold that the
  weights predict 6.4 px from the limb, for frames 2 % apart, stayed at 1.29, 1.17 and 1.15 %. Never lower
  `moon_guard_px` below the declared limb loss to gain pixels.
- `"time"` or `"random"` elsewhere: a frame is masked along that curve (a cloud or defect mask). Look at
  `effective_frames.npy` there and feather what cuts it.
- `"effective frames"` (grain): the light may agree, but the noise changes abruptly, and a filter that normalises
  by the local noise draws that too.

**The two verdicts.** `seams:` judges every pixel that has weight. `seams, corona only:` leaves out what is not
corona, and is the one that decides whether to filter, on two conditions: the lines that only the first lists are
told to the user, and after `ael filters` the map is looked at (`inner_limit_map.png`), because corona coloured
there as limb, prominence or bead was not judged. If the first fails and the second passes, every failing
line is on the limb, a prominence or a bead: tell the user where, and go on. The map of what is not corona is made
from the stack itself unless the recipe gives one (`"inner_limit_core"`: the `inner_limit_core.npy` that
`ael filters` wrote for an earlier stack), and the verdict says which. A noisier stack marks more pixels as not
corona, and what is marked is not judged: to compare two recipes give both the same map. A pass of the corona
verdict vouches for the pixels that were judged and the patterns that were tried, no more. With
`"empty_pixels": "fill"` both verdicts are WARN at best: the border of the filled patch is not followed, and it is
the licence the user chose.

**The `moon:` line** comes before both verdicts when the frames were given Moon radii more than 1 px apart. The
Moon has one size during a totality; a frame with a smaller radius (a long exposure, whose limb is overexposed)
is taken to show corona where it shows its own Moon. Use one radius from the shortest exposures in reference coordinates (convert to native pixels per frame) and
stack again: no verdict of that stack is a pass. In the same way, a line that only `seams:` lists, within a few
pixels of the limb and shown by a long exposure, is not a prominence: that exposure is burnt there, or under its
own Moon.

**`frame_mismatch`** is the most that two frames disagree about the same pixel, as a fraction of the light. The
stack measures it: in cells of 16 px between 1.15 and 2.5 solar radii, the gap between the 5th and the 95th
percentile of the ratios of the frames to the stack, then the median over the cells. The verdict uses that
figure and never less than 0.02, which is what is assumed when nothing can be measured. The frames of 2026,
taken with the Sun 9° high, disagreed by 6.3 %; one scale per frame left 5.2 %, because most of it changes across
the field; matched (`"match_frames": true`), 1.2 %. Declare a value only if you measured it better. Do not lower
it to obtain a pass.

### Of `ael seams` (the effect: lines along the limb)

| Verdict | What it means | What to do |
|---|---|---|
| **PASS** | With `--against`: the change introduced no line. Alone: nothing above the thresholds | Go on |
| **WARN** / **FAIL** (only with `--against`) | The change introduced a line: there the new version has a fold that the other one has not. WARN is above everything the accepted arc shows, FAIL above twice it | The new recipe, layer or mask made it. Find which by changing one thing at a time, cure it there, and run again. **A WARN is not a pass**: on the 2026 image the lines marked by eye in one version were all at that level. Show the place to the user |
| **CANDIDATES** (alone) | Lines along the limb that may be real structure or seams | It is not a verdict. Look at each place in the picture. A candidate is a seam only if the `seams:` verdict of the stack shows a line there, or if it moves or vanishes when the recipe changes. **Never cure a candidate that is real structure** |
| **NOT JUDGED** | No threshold, no sample, or the reference arc has no data: none at all, or none at a distance where the rest of the limb has, nor within 1 px of it (a line there would have no threshold; the note says from where to where) | This is not a pass. Choose an arc with data at every distance, or leave those distances out with `--from-px` and `--reach-px` and say so |

`worst` lists only the lines that the change introduced, strongest first: on a PASS it is empty. `removed` lists
the lines that the other version had and the new one has not: that is how a cure is shown. Every line gives the
fold of both versions along its arc (`fold_new`, `fold_old`). A line that changed sign — bright in one version,
dark in the other — is a new line, not a removed one: it is in `worst`, with `sign_flip` true, whenever the new
fold alone is above the threshold. Read `samples_judged` and `judged_fraction`: a check that measured half the
limb has checked half the limb, and only samples that have a threshold are counted.

**Two comparisons, two questions.** The new version against the previous one says what the change of recipe did.
The picture with a layer against the picture without it says what that layer draws. They need not agree, and
neither replaces the other: a layer kept from the previous version passes the first and can fail the second.
Report both verdicts, each with its places, and call clean only what is PASS in both.

## What never to do

1. **Never count frames to choose them** ("if at least N frames are clean here, use only those"). A count is a
   threshold that follows a curve.
2. **Never cut a weight** at a distance, a brightness, an exposure or the border of a frame. Every source enters
   and leaves through one continuous curve wide enough for its share to change slowly. A ramp that starts
   abruptly is a cut too.
3. **Keep at zero what is physically invalid**: under the Moon, inside the declared limb loss, saturated, without
   data. "No thresholds" is about how a weight approaches zero, never about letting bad samples in.
4. **Never cure a line by moving the threshold**, by widening a blend at the line, or by smoothing, masking or
   repainting the filter layer over it. Remove the cut at the weights and redo everything above it.
5. **Never blend two recipes by distance to the limb.** If two recipes must meet, let them meet across angle.
6. **A place is not a cause.** That a line lies where a threshold is does not prove the threshold makes it. Change
   that one parameter and see the line move or vanish.
7. **Look all around, at every distance**, on the linear stack, on the strongest filter layer and on the saved
   picture — not where the last line was. And judge the change against the previous version, not the image alone:
   beside the limb, real structure reads like a seam.
8. **A control that measured nothing has not passed.** Read `samples_judged` and `judged_fraction`; plant a known
   line and see the control find it.
9. **A layer made on an older stack carries the old seams**, and adds one along the edge of its mask. After any
   change to the stack, list every visible layer that was not computed again from the new stack. Regenerate each,
   or judge the picture with that layer on against the picture with it off (`ael seams --input with.npy --against
   without.npy --levels`). Judging the new version against the previous one does not see those lines: both
   versions have them. A layer that can be neither computed again nor switched off, such as an opaque base made by
   hand, is not verified by any of this: say so in the first line of your report.

## What was measured

All on the 2026 image; the fold is the second difference of the logarithm of the light across 1 px, averaged over
6° of limb.

- **What the eye marks.** The lines the author marked read 0.31 to 0.74 % in the linear stack. The side he never
  marked reads 0.07 % rms (99th percentile 0.25 %). After the filters a 0.1 % fold is 1 to 2 levels of 255.
- **Injection into the clean stack.** The picture that a recipe makes of a 2 % disagreement was multiplied into
  the stack without seams, the strongest detail filter was run with and without it, and the change was read with
  the detector above, in units where the accepted side reaches 1.05:

  | Recipe (2 % disagreement) | Fold in the stack | Change in the filter layer |
  |---|---|---|
  | "use only the clean frames where there are enough" (the recipe that drew the marked lines) | 0.44 % | 3.4 |
  | a hard cut 4 px outside each frame's limb | 0.48 % | 1.3 |
  | the library's limb ramp (`moon_guard_px` 2, `limb_fade_px` 4), disagreement growing with time | 0.07 % | 0.26 |
  | the same with `limb_fade_px` 12 | 0.06 % | 0.19 |
  | `"handover": "exposure"`, one exposure against the others | 0.23 % | 2.1 |
  | `"handover": "gradual"`, the same | 0.08 % | 0.52 |

  So a fold of about 0.1 % is where the filter layer reaches the largest readings of the accepted side, and the
  lines marked by eye start at 0.3 %: the WARN and FAIL levels.
- **Broad folds are reported, not judged.** Beside the two points of the limb where the Moon slides along it, the
  frames enter in time order within a few pixels whatever the ramp. With the library's ramp that is a soft bend of
  0.8 % across 4 px; injected, it changed the filter layer by 0.6 where the accepted side reaches 2.4. No fold
  that broad was ever marked by eye.
- **The command on the real image**, with the thresholds read on the side the author never marked. The stack made
  with the old recipe, judged against the cured one, fails at three of the places that had been marked by eye and
  nowhere else: folds of 0.5 to 0.9 % where the cured stack has 0.05 to 0.3 %. The strongest detail filter, run on
  each stack, says the same: the layer of the old stack fails at those three places, with folds 9 to 27 times
  those of the other layer, and the layer of the cured stack introduces no line. The saved picture of that
  version, judged against the accepted one, fails at the same places (5 to 8 levels of 255 against 0.3 to 1.7);
  the other way round the accepted picture introduces no line and removes fifteen (with arcs of 2°, one WARN at
  the place described under "What is not solved", and seventeen removed). The same image against itself
  gives nothing, and a step planted along 30° of limb is found where it was planted. The cured stack alone gives
  130 candidates, the strongest a fold of 52 % at the chromosphere.
- **A layer made on the older stack, on against off.** With the finishing layer of the older stack on, the picture
  has lines that it has not with the layer off, all at the WARN level: one of 38 px with the default arc, and three
  with arcs of 2°. Three of the four are at the two places marked by eye in that version. The fourth, at 5 px from
  the limb and about 4° from the nearest mark, had not been marked. It and the one at 6.5 px are above the
  threshold along 11 and 12 px and do not show with the default arc. With that layer cut back there, none, with
  either arc. Judged against the previous version, the same picture shows none of them: both versions had the
  layer.
- **A synthetic ladder through `ael stack`** (76 frames, five exposures from 1/2000 to 1/8 s, the same geometry):
  with the default `"handover": "exposure"` the verdict is WARN: a connected line of pixels at 0.1 % or more,
  1400 px from end to end, with a peak of 0.24 %, on the isophote where 1/125 s nears saturation; with
  `"gradual"` it is PASS, 0.08 %. The limb ramp makes no line in either — in that ladder 1/125 s burns out to
  1.12 radii, so only two exposures four times apart meet beside the limb, which real frames do not do (see
  above). A ramp of 0.05 px, almost a cut, reads 0.35 % at 3 to 5 px from the limb.
- **From zero, on the real frames.** A smaller language model, shut in with this library and the 1,168 RAW files
  of one telescope as they left the camera, and nothing else, calibrated, registered and stacked 67 frames of the
  totality (15 exposures from 1/3200 to 10 s) following the guide as it then was, which gave only the ramp of the
  weight. One run, six stacks, and `seams: FAIL` on all six: 58, 35, 34, 38, 44 and 44 lines. The first four also
  carried a registration error of the model's own, which it found and corrected. The last two did not, and they
  had what the guide then recommended: the ramp widened from 4 to 12 px, the taper started earlier. The model
  said so in the first lines of its report. The synthetic ladder above had no long exposure coming in among short
  ones; the scene with bursts was written for that.

  The last recipe of that run, stacked again three ways, each judged with the same map of what is not corona
  (8,161 pixels left out) and with what its frames were measured to disagree by:

  | Recipe | The frames disagree by | `seams:` | `seams, corona only:` |
  |---|---|---|---|
  | By weight, as it was | 6.3 % | FAIL, 43 lines | FAIL, 32 lines, up to 4.8 % |
  | `"entry": "share"` | 6.3 % | FAIL, 37 lines | WARN, 29 lines, up to 1.4 % |
  | `"entry": "share"` and `"match_frames": true` | 1.2 % (the check uses 2 %) | WARN, 6 lines, all on one prominence | WARN, 0 lines |

  No row is a PASS: the user of that run chose to fill 5,759 pixels beside the Moon, and the border of a fill is
  not followed. In the third row 36 frames were matched by their field and 31, too faint, by one scale each.
  With the 2 % that the check assumed before it measured, the share alone read 6 lines and none in the corona:
  the measure is what showed that the frames had to be matched too. Against the stack by weight, the grain of
  the third rises by 8, 18 and 11 % at 5–8, 8–12 and 12–18 px from the limb and by nothing from 18 px on (nothing
  was measured closer than 5 px): where a long exposure is held back the short ones count for more. An earlier run took 5.7 minutes instead of 2.6.
- **From zero a second time, with the three settings.** The same model, shut in again with the library as it then
  was and the same RAW files, followed the template: `"handover": "gradual"`, `"entry": "share"`,
  `"match_frames": true`, on a canvas that holds every frame (`"canvas": "union"`). Its stack: `seams: FAIL` with
  19 lines, `seams, corona only: WARN` with 6. It said so in its report and went on, as the guide then told it
  to. Two causes, neither of them in the first run:
  - **The six lines ran along the four borders of the picture**, with bounding-box diagonals up to 8,374 px. The frames had drifted
    18 px one way and 21 px the other, so their sensors ended a few pixels apart. The bursts of the contacts
    reached farthest, and a long exposure ended two to four pixels behind them. The level of a frame was its ramp
    as a fraction of the ramp of the frame farthest in; near the border of the data both are small, and their ratio
    grows within the lag between the two frames, not within the ramp (the share of the long exposure bent by 7 to
    12 % per pixel where a ramp of 12 px bends by 3). Now all the frames end together at the edges of the sensors
    (`"edges": "common"`): on the same recipe no line is left along any border, and 468,142 pixels, 1.4 % of the
    canvas, are left without data. With `"edges": "own"`, each frame by its own ramp, the borders are clean too
    and two corners keep a line of 33 px.
  - **The failing lines were 4 to 5 px outside the limb**, shown by the exposures of 1, 2 and 10 s, which are
    burnt there. The model had measured the Moon on every exposure and given each frame the radius it found:
    452.8 px on the bursts, 443.1 px on the frames of 10 s, where the inner corona spills over the limb. Those
    frames were then taken to show corona where they show their own Moon. With one radius for every frame no line
    fails. The corona verdict had left those lines out, because the map made from that stack marked the pixels as
    not corona. The stack now says `moon: WARN` when the radii differ, no verdict of such a stack is a pass, and
    the guide says what a line shown by a long exposure beside the limb means.

  With both corrected, that recipe gives `seams: WARN` with 3 lines (two on one prominence, one 8 px from the
  limb) and `seams, corona only: WARN` with 0 lines: the warning that is left is the fill.
- **From zero a third time, with the revised prototype.** The same model, shut in again with the same RAW
  files, gave every frame one Moon radius (453.2 px), kept the three settings of the template and stacked once:
  `seams: WARN` with 4 lines (three on one prominence, one 11 px from the limb) and `seams, corona only: WARN`
  with 0 lines; 482,056 pixels at the border of the picture left without data. Its report says each of those
  things. The same recipe by weight and without matching the frames, judged with the map of its own filters,
  has 487 lines in the corona. One run of one model on one eclipse: an indication, not a proof. It took a guard
  of 8 px from the loss of light it measured beside the limb, with a visible band about 6 to 8 px wide, and in the
  strongest filter layer that band shows as a smoother strip along the limb, from 190° to 50°. It is the licence
  the user asked for and both the stack and the report declare it; no check follows its border.
- **This guide, read by a smaller model.** A smaller language model was given this library and nothing else, once
  for each of two cases. With the synthetic ladder and the default handover it read the WARN, set
  `"handover": "gradual"` in a new recipe, stacked again and got PASS. With three saved pictures (the previous
  version, the new one, and the new one with its kept finishing layer off) it ran both comparisons with both
  arcs, named the kept layer as what draws the lines, and moved no threshold. One run per case: an indication,
  not a proof. Four things it found unclear are now stated above: where the reference arc comes from, that a
  layer in display levels has no fixed levels, what `worst` and `removed` list, and that the two comparisons
  answer different questions.
- **What a second reader got through, now closed.** A reviewer with the code planted three defects that the
  checks let pass: a bright line turned into a dark one of the same strength (read as a line removed), a line at
  a distance where the accepted arc had no data (no threshold, and its samples still counted as judged), and
  shares that bend only along the diagonals (the bound read zero where the stack did fold). The three are
  tests now. The same reader found that the length of a line is the diagonal of the box that holds it, not the
  length along the curve: the text above says so. The second defect was first closed by refusing to judge
  whenever the accepted arc lacked a distance. On a real image that refused everything, because the arc started
  a fraction of a pixel farther out than another stretch of the limb. So a distance within 1 px of one with a
  reference is now judged against that neighbour's threshold and counted apart, and a line planted on such a
  distance fails; farther than that it is still NOT JUDGED.

## What is not solved

- **Thresholds come from one image**, one focal length and one filter strength. They are where to start, not
  constants of nature.
- **The check sees per-frame brightness errors in the patterns it tries**: time, each exposure, two random
  labellings. A change of frames balanced in all of them goes unseen (`share_turnover` sees it, when the weights
  can be kept). It does not see errors that vary *inside* a frame: the light lost beside the limb, registration,
  non-linearity near the ceiling. A PASS is "none of the tested patterns makes a line".
- **Nothing after the stack is followed**: the fusion of two telescopes, a mask, a layer inherited from an older
  version. Only `ael seams` on the result can find those, and it finds lines parallel to the Moon's limb, not
  along an isophote, the border of a frame, the edge of a mask or the border between two telescopes. There,
  measure by hand: profiles across that contour, along its normal, on the saved file, with the layer on and off.
- **A line that both versions share is not seen.** That is what judging a change means. A layer inherited from an
  older stack, a mask or a retouch that was already there must be judged on against off, and no command lists
  those layers for you.
- **Short lines need a finer arc.** With the default 6° a line shorter than 30 px is diluted; with 2° the reading
  is noisier and the thresholds of the accepted arc rise with it.
- **Judging a change needs another version.** For the first image of an eclipse there is none: the verdicts of the
  stack are then the only judges, and `ael seams` alone gives places to look at. A person's eye on the strongest
  filter layer is still the last check.
- **The first pixels beside the disc.** Nothing is judged within 3 px of missing data: there the edge of the data
  makes a fold of its own in every detail filter, whatever the weights. On the 2026 image two recipes without
  thresholds differed in the first 2 to 4 px and neither was better: one deepened a dark line along one arc, the
  other along another.
- **Not every marked line was a seam of the stack.** Of the lines marked on that image, part of one stayed and its
  origin is open, one short stretch got slightly worse, and two did not come from the recipe of the stack at all.
  The command shows the one that stayed: at that place the cured stack still has a fold of 0.29 % (the old one had
  0.87 %), and 1.5 px closer to the limb its fold is larger than the old one's (0.27 % against 0.14 %), so the cure
  itself fails there when it is judged against the old stack. In the strongest filter layer that place stays
  below what the accepted side shows, with either arc. On the saved picture it does with the default arc; with
  arcs of 2° it is a WARN: a fold of 4.4 levels of 255 where the older picture had 3.0.
- **The change mixes two things**: what the new version puts and what a removed line took with it. A strong line
  has weaker lobes of the opposite sign on both sides, and they go when the line goes. Read the fold of each
  version in the report (`fold_new`, `fold_old`), not only the change.
- **Few frames is not a seam.** Along one arc of that image only four frames see the corona beside the limb. The
  grain is coarser there, the map of effective frames shows it, and no weighting changes it.
- **The share costs grain where it holds a frame back**, 8 to 18 % between 5 and 18 px from the limb on the frames
  of 2026 (nothing was measured closer), and the inner limit, which finds beads by the colour of single pixels,
  then marks more corona as not corona there (2.7 % of it between 6 and 20 px from the limb and away from the
  contact point, against 1.7 %). Look at `inner_limit_map.png`.
- **What the frames disagree by is measured where they have light, and inside the same frames.** The 1.2 % left
  after the match is the residue of the frames that could be measured, between 1.15 and 2.5 solar radii. The
  bursts of the contacts are too faint there: they get one scale each, measured beside the limb where an error
  of their black level counts for a percent or two, and nothing says how they disagree across the field. A frame
  that cannot be matched at all keeps, for the verdict, what the frames disagreed by before the match.
- **The lines that are not on corona are still in the stack.** The second verdict leaves them out because the
  detail filters do not act there; the linear stack and the display base keep them.
- **One eclipse, one telescope, one model.** The settings were measured on the frames of 2026 and on a synthetic
  scene, and tried from zero three times by the same smaller model: only the third run left no line in the
  corona. Nothing was tried on a second eclipse.
- **The fill is not followed, and it shows.** With `"empty_pixels": "fill"` the band beside the Moon is made of
  frames within the guard of their own limb. Its width depends on the geometry (a guard of 8 px in the third run), darker than
  the corona beside it, and the strongest filter layer shows it as a strip along the limb. The verdict is then a
  WARN at best and says how many pixels; nothing judges the border of that band.
- **The edges of the sensors.** With `"edges": "common"` the ring where some frame has no data is left without
  data: as wide as the frames drifted. With `"own"` it has data, and where the frames that reach farthest on two
  sides are not the same (two corners, when the drift is oblique) the border of the data is a staircase of frame
  corners and a short line stays.
- **The command-line workflow requires an explicit recipe.** The RAW connectors select all three settings. `"entry": "share"` and `"match_frames"` do not work with two bands
  (`band_sigma_px`, the recipe for clouds), and the share stops above 6 GiB of kept pixels.
- **Not every frame can be matched.** The bursts of the contacts hold too little light where they overlap the
  others. In 2026, 31 of 67 frames received one scale each. Frames too faint for even that stay unchanged. These short exposures make the first
  pixels beside the limb. The match divides: far from the Sun, where frames differ by their sky, it matches
  levels and corrects nothing: the faint corona over that sky is scaled with it, so a matched stack is not for
  measuring the sky, the extinction or the brightness of the outer corona. And it brings the frames to their
  own stack: whether the brightness of the corona is kept at the scale of the match (48 px) was not measured
  against anything outside the stack; on the 2026 frames the matched stack differs from the unmatched one by 0.4 %
  or less in the median of every ring out to 400 px, and by up to 2.2 % in a sector.
- **The first pixels of the data, also at the border of the picture.** Where the first frame begins, the second
  one cannot come in gradually against anything. With frames of 6 % apart a fold of 0.3 % was measured 3 to 14 px
  from the border of a synthetic picture, in bits shorter than 20 px at its corners.
- **The map of what is not corona is made from the stack that is being judged**, unless the recipe gives one. A
  noisier stack marks more of the corona, and what is marked is not judged.
- **The RAW connectors select both settings for multi-frame runs.** See [the coverage guide](INNER_CORONA.md).
- The change of grain has no threshold set by eye: it only warns.
- With two bands (`band_sigma_px`) the light is in the coarse band, so its weights are the ones followed.
  Pixels taken with `"empty_pixels": "fill"` are a patch made apart: the verdict says so and is never a clean PASS.


## Reading a receipt

Use the full verdict for each region. A warning can have `passed: true` because the weights
have no failing line in that test. Only `clean_pass: true` means PASS. A missing corona
verdict comes with `corona_not_judged`. The `inner_30px` counts show how much observed area
close to the Moon the zone map removed from this test before any optional fill. Inspect this
map before accepting a result. The frames listed under `frame_mismatch.not_measured_in_ring`
lack a reliable measurement there, even when they received one scale beside the limb.
A low residual for the brighter frames cannot establish agreement in those faint frames.
