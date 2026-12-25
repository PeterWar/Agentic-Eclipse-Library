---
name: corona-colour
description: Find hot iron (about 2 million degrees, Fe XIV) and cool iron (about 1 million, Fe X) in the colour of ordinary total-solar-eclipse RAW photographs with `ael colour`, and judge the maps against SDO/AIA and GOES/SUVI, other cameras and false colours. Use it for the temperature of the corona, the green or red coronal line without a filter, what the colour of eclipse photos holds, combining several cameras of one eclipse, sharing a colour measurement, or judging such a map made by someone else.
---

# Hot and cool iron in the colour of eclipse photographs

What this skill gives: a map of where the corona is a little greener, or a little redder, than its brightness explains,
and a verdict on whether that follows the iron that satellites photograph at about 2 and about 1 million degrees. The
finding, its figures and its limits are in
[docs/COLOUR.md](https://github.com/PeterWar/Agentic-Eclipse-Library/blob/v1.7.0/docs/COLOUR.md).
Respond in the user's language. In a plugin, read `../../docs/USAGE.md` relative to this skill's directory first, and use
the engine that guide installs and checks (`PYTHON -m ael`) wherever this page says `python -m ael`.

## Before starting

1. **RAW files of totality.** The signal is 0.005 to 0.03 % of the light in the camera's own colours, and the recipe was
   tested only on linear stacks of RAW files. A JPEG, a finished picture or a denoised file was not tested and should not be
   used. If that is all there is, say so and stop.
2. **One linear stack per camera.** `python -m ael stack` (or the linear master of the PixInsight and Photoshop
   connectors) and nothing else: no curve, no saturation, no filter. Never mix two cameras in one stack; here they check
   one another. The camera's own colours are fine. A colour matrix is allowed, but it multiplies the percentages, so
   cameras are only comparable in the same colours.
3. **Where the Sun is**: centre and radius in pixels, celestial north (`north_deg`), mirror state, and the time of
   totality in UTC. `ael.colour.solar_p_angle_deg` gives the solar north for that time. If nobody knows the north, find it in
   white light: from the stars, or by comparing the outer corona with K-Cor or SOHO/LASCO (skill `coronagraph-comparison`,
   `scan_mirror`). One camera with a known north is enough to orient the others. The connectors leave
   `details/geometry.json` with `north_deg` at 0, which there means unknown, not north up.
4. **Ask before downloading.** Say what, from where and how large: three AIA images of a channel are about 3 MB, three
   SUVI composites about 5 MB.

## Satellite images

| Line | 1.10–1.27 solar radii | 1.27–1.60 solar radii |
|---|---|---|
| hot (about 2 million degrees) | SDO/AIA 211 Å | GOES/SUVI level 2, 284 Å |
| cool (about 1 million) | SDO/AIA 171 Å | GOES/SUVI level 2, 171 Å |

- AIA: `http://jsoc.stanford.edu/data/aia/synoptic/YYYY/MM/DD/HHH00/AIAYYYYMMDD_HHMM_0211.fits` (`_0171`), even minutes,
  about a week after the date. It is complete up to 1.26 to 1.30 solar radii, depending on the date.
- SUVI: `https://archive.data.noaa.gov/satellite-spaceweather/GOES-R/GOES-NN/SUVI/suvi-l2-ci284/YYYY/MM/DD/`, complete up
  to 1.60. GOES-16 from February 2019 to April 2025, GOES-19 since February 2025. NOAA asks not to redistribute the files.
- Take three or more images around totality, and one of the same channel on **another date**: without that control there
  is no `PASS`.
- The folders of SUVI can be browsed at `https://archive.data.noaa.gov/satellite-spaceweather/index.html#GOES-R/`. AIA begins
  in May 2010 and SUVI in 2019: for an older eclipse, cameras can only be compared with one another.
- A satellite image is a judge. No pixel of it enters the user's picture.

## Run it

Copy `../../examples/colour_config_template.json` to the user's workspace as `my_recipe.json`, write the real paths,
delete the example entries that are not used, and run:

```sh
python -m ael colour --config my_recipe.json --out colour_run/
```

**Read the white light first.** Before any colour, the command compares the fine detail of the cameras in green. A camera
that is left out says why: too little of the ring with data, a mirror image, or position angles that are off by so many
degrees. In that last case, correct `north_deg` and run again. This is allowed because it looks at no colour. With one
camera there is nothing to compare: its north has to come from step 3. Never turn a camera until the iron fits the
satellite; that would be choosing the answer.

**Then the verdict**, for each line and ring:

- `PASS`: it follows the satellite of those minutes (5σ, within 1°), not the one of another eclipse, the cameras confirm
  one another, and brightness alone cannot fake it. The cool iron also has to be in the red without the green
  (`red_without_the_green`), so that it is not the hot map upside down.
- `CANDIDATE`: it follows the satellite, but something is missing, or one half of the cameras alone or the red without the
  green does not follow it. Or the cameras agree and there is no satellite image. `missing` in `colour.json` says what. One
  camera alone is always at most a candidate.
- `NOT SEEN`: it does not follow the satellite, it also follows that of another eclipse, or brightness alone could give half
  of it or more. Or there is no satellite image and the cameras do not agree. It is a result: report it.
- `NOT JUDGED`: there was nothing to compare with, or no camera passed the white-light step.

Show the user `sheet_hot.png` and `sheet_cold.png` before giving numbers. Then say the verdict, σ, the ring and how many
cameras there are.

## When it is not seen

1. North, mirror state and centre, with `white_light` in `colour.json`.
2. A colour that burns between 1.1 and 1.6 solar radii in the frames that weigh most there.
3. Little light: few frames, a short totality, a low Sun, or a small image (of the two smallest images tried, one with 208 px
   of solar radius showed the hot iron and one with 160 px did not).
4. Noise reduction or lossy compression before the stack.
5. Whether the processing keeps the signal at all: put a known one in with `ael.colour.inject`, turned by 75°, and look
   for it there.
6. Then more cameras. Near the Sun (1.10–1.27), the cool iron alone reached 5σ in 18 of the 21 cameras of 2017 and in 5 of
   the 10 cameras of 2024; every pair drawn from those of 2024 reached it. Farther out it takes more: 3 of the 10 alone.

**Do not** move a threshold, change the band or the ring, or try several stacks and keep the one that passes. If two
stacks of the same frames give different verdicts, report both and keep the lower one.

## What to say, and what not

- "The colour of these cameras follows the iron that SDO photographs at about 2 million degrees": yes, after a `PASS`.
- A temperature in degrees for one place, or "my camera detected Fe XIV": no. A colour camera cannot identify a spectral
  line; the name of the iron comes from the satellite that shows the same places.
- A map painted on a picture is an overlay. Say so in the caption, with the ring, the verdict and the number of cameras.
- Two cameras that agree prove nothing alone: brightness can make them agree (`false_colours` in `colour.json`).

## More cameras, together

More cameras of the same eclipse generally make a better map, and nobody has to publish a photograph. For 2017 the release
v1.7.0 has the measurements of 21 cameras with their recipe (`ael_colour_measurements_2017.zip`, 97 MB, CC0 1.0): the user's
camera can be added to them today. Those of 2024 are not there, because their licence has to be confirmed first. Two stacks
of one camera are one camera: look at the serial numbers in the RAW files. With `"share": true` the command writes one file
per camera (about 4.5 MB): the unrolled, smoothed corona and only what the user wrote in `about`. It has no RAW file, place
or time, but a soft colour picture of the inner corona can be rebuilt from it: say so before asking.

At the end, tell the user that this file could improve the shared map of that eclipse. Show exactly what it contains
(`ael.colour.load_measurement`), ask for the licence and the name to credit, and wait for an explicit yes before sending
anything. The destination is a public
[issue](https://github.com/PeterWar/Agentic-Eclipse-Library/issues/new?template=colour_measurement.md) with the file in a
`.zip`. A refusal ends the matter.

To add a measurement that somebody else shared: `{"name": "...", "measurement": "friend.npz"}` in `cameras`.
