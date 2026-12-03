# Seams: the lines a stack draws where it changes its frames

*What a seam is, the check that `ael stack` makes by itself, the command that judges a change between two versions
of an image, how to read both verdicts, what never to do, what was measured and what is not solved. Everything here was
found on one image — the total solar eclipse of 12 August 2026, 440 px per solar radius, 76 frames during which the
Moon moves 28.5 px — where the author marked every line by eye, version after version.*

## The problem, in five sentences

A stack is a weighted mean of frames that never agree exactly: on that image by a percent or two (sky,
transparency, an exposure time, a black level, the light each frame loses beside its own limb). Where every frame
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

1. **`ael stack` follows its own weights** (`ael.seams.Provenance`). While stacking, with the very weights of the
   stack, it stacks a few *labels* instead of the pixels: each frame is given a brightness error — growing with
   time, one exposure against the others, at random — and the result is the picture the recipe would make of a
   perfectly smooth scene. Any structure in it is made by the recipe, not by the corona. For a per-frame
   brightness error this is exact: the relative error of the linear stack *is* that picture times the error (the
   tests check it on a real stack). The verdict is printed, returned and written to the receipt, with two maps to
   look at: `effective_frames.npy` (how many frames make each pixel) and `seams.png` (the predicted fold).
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
it made the stack, whatever the verdict: read its `seams:` line, or `parameters.seams.verdict` in `receipt.json`.
`limb_folds.png` is the fold across 1 px, unrolled: the angle runs from left (0°, the top of the image) to right,
clockwise, and the distance from the limb grows downwards, from the first judged pixel to the last. Two keys of
the stack recipe: `"frame_mismatch"` (0.02) and `"seams"` (`true`; `false` turns the check off — it costs one float32 map of
the canvas per label, about seven for a ladder of five exposures).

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
- `"time"` or `"random 1"` close to the Moon: frames enter beside their own limb too abruptly. **Cure:** a wider
  `"limb_fade_px"`. Never lower `moon_guard_px` below the declared limb loss to gain pixels.
- `"time"` or `"random"` elsewhere: a frame ends or is masked along that curve (its border, a cloud or defect
  mask). Look at `effective_frames.npy` there and feather what cuts it.
- `"effective frames"` (grain): the light may agree, but the noise changes abruptly, and a filter that normalises
  by the local noise draws that too.

**`frame_mismatch`** is the most that two frames disagree about the same pixel, as a fraction of the light. 0.02
is what the 2026 frames did. Measure yours where two frames both see clean corona (the ratio of the same pixels,
well away from the Moon and from saturation) and declare it. Do not lower it to obtain a pass.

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
  `"gradual"` it is PASS, 0.08 %. The limb ramp makes no line in either. A ramp of
  0.05 px, almost a cut, reads 0.35 % at 3 to 5 px from the limb.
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
- **Judging a change needs another version.** For the first image of an eclipse there is none: the verdict of the
  stack is then the only judge, and `ael seams` alone gives places to look at. A person's eye on the strongest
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
- **`frame_mismatch` is declared, not measured by the library**, and the change of grain has no threshold set by
  eye: it only warns.
- With two bands (`band_sigma_px`) the light is in the coarse band, so its weights are the ones followed.
  Pixels taken with `"empty_pixels": "fill"` are a patch made apart: the verdict says so and is never a clean PASS.
