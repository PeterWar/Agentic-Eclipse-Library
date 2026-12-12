# Reading a dark edge in an eclipse stack

Start with the shortest exposure that reached the stack. A prominence can clip in every long
exposure. Where the Moon hides the corona in one frame and the sensor clips it in the others,
the black area can extend beyond the disc on just one side. Changing the number of frames may
have no effect if none of the added frames measures that light.

## Compare two runs

1. Keep each output folder. Compare the runtime, camera, ISO, reference, exposure list and
   `left_out` in `AEL receipt.json`. Check the **used** frames under `registration`.
   Inspect the measured radii and the frames that supplied the shared radius. Registration,
   a change in pointing, saturation and a photometric rejection are different causes.
2. Open `details/stack_receipt.json`. Compare the input digests, recipe, geometry, frame weights,
   number of unmatched frames and the two seam verdicts. A successful old image alone cannot
   identify the recipe that produced it. The receipt contains paths to temporary intermediate
   files. Reprocessing also needs the original files, including the calibration files.
3. Inspect `details/empty.npy`, a boolean map around the base Moon. It records missing samples
   inside the common field. The geometric prediction alone cannot see clipping, bad pixels or
   missing calibration values. Inspect the shortest RAWs for saturation before concluding that
   the measured radius is wrong. A dark exposure can measure a repeatable sensor signal. It
   cannot recover clipped light. Check time, temperature and ISO before interpreting its effect.
4. Compare `details/seams.png` (when available) and `details/inner_limit_map.png` at full
   resolution with the strongest detail layer. The seam test checks changes in frame weights.
   The protection map is inferred from this stack and can misclassify structure. A long exposure
   dominating right beside the limb calls for a check of the radii, saturation and the map even
   if the corona-only verdict is clear.

## What the connectors change

The RAW paths sort the input list, reject ambiguous duplicate light names, use one radius measured
from the shortest retained exposure with an unsaturated limb fit and keep each frame's own
centre. If every measured limb has saturation, they use the shortest available fit and warn. They select
the middle of the lunar track and leave missing measurements empty. They taper the handover
between exposures, limit the share of an entering frame over 12 pixels, keep the common sensor
field and match the frames over the same observed pixels. The full canvas can therefore have
an empty border. The common field must cover at least 90% of the combined footprint.
If drift removes more, register a consistent group of frames. A match can affect photometry.
Keep an unmatched control for sky, extinction and outer-corona measurements. The grain can
increase near the limb when fewer exposures contribute.

The 2 pixel guard on each input frame is an assumption. With a blurred limb, measure the loss
and set the guard in a [custom recipe](DEVELOP.md). The connectors use zero additional margin
around the displayed Moon. The data decide which neighbouring pixels are corona. A single
frame has no handover and cannot test seams. For several frames, a missing or failed corona
verdict stops automatic filtering and leaves diagnostics. Warnings require inspection.
A layer that fails its enforced checks stays out of the composite. See [the map](INNER_LIMIT.md)
and [what a seam test can miss](SEAMS.md).

## Filter experiments

The normal NRGF uses the chain anchored on whole rings. An experimental alternative weights
the outward quadratic profile fit by angular coverage. For adjacent rings it measures changes
of mean and standard deviation on angles observed in both rings. It fits the logarithms of
these statistics on runs of observed rings. It never writes into an unobserved part of the image.
Supply `nrgf_sky_sigma` in a filter recipe with `nrgf`, or to the RAW Python workflow, only
after measuring a positive sky noise in the same linear luminance units. Omit it for the
standard profile. It is not a switch in the dialogs.

On two layers of one 2026 image the largest measured departure in the limb profile fell
from 3.174 to 1.956 and from 2.882 to 1.771 levels out of 255. Those results used the
green plane and a measured scale for that image. They do not predict the result on a new
luminance image. Tests with displaced artificial boundaries still exceeded the absolute
limits. The local RHEF changes stayed out because one raised the first-pixel error and the
other raised the jump at a field edge. An angular high-pass variant improved two of three
hole tests. A change to SWAP reduced errors but left large residuals. Neither is a default.

The plain WOW and both rotational gradients now normalise positive light by its median
before taking logarithms. An exactly uniform input then starts at zero. This removes a
numerical texture in the null test. It does not repair errors on real sharp edges.
For a polar transform, compare the same coordinates before and after adding an empty
border. Interpolation support must include every tap of the higher-order kernel.
