# Hot and cool iron in the colour of ordinary eclipse photographs

![The solar corona of 12 August 2026 with patches of orange close to the Moon](images/V181_ferro_calent.jpg)

*The corona of 12 August 2026 from Grajal de Campos (León, Spain); solar north is at one o'clock. Orange is painted over the
finished picture. It marks the strongest patches where the light of two ordinary cameras is a little greener than its
brightness explains, and where both cameras agree. More than four fifths of the painted area falls on bright places of the
satellites' images of iron at about 2 million degrees, after the same treatment ([the figures, also without the
treatment](VALIDATION_1.7.0.md#5-other-checks)). A place without orange can also have hot iron. Up to 1.27 solar radii the
result is a `PASS`; from there to 1.60, where two thirds of the orange is, it is a `CANDIDATE` ([what that
means](#what-was-found)). The bottom right corner (1.3 % of the frame), which no camera covered, is a graphic reconstruction.
Photograph © Pere Guerra Serra.*

Distances are counted from the centre of the Sun in solar radii: 1.00 is its edge, and 1.27 is about a quarter of a radius
above it.

## In short

- The light of the corona is almost white. When everything that its brightness explains is taken out of the fine detail of
  the three colours of a camera (0.5° to 3° along each circle around the Sun), about a thousandth of the light, or less, is
  left. Part of that is noise, and part is brightness that the recipe could not remove. Beneath them are the same structures
  that satellites see in the ultraviolet. **The green follows iron at about 2 million degrees and the red follows iron at
  about 1 million.**
- It has been checked with 33 cameras at three eclipses against images of the satellites SDO and GOES. Both irons came out in
  2017 and 2024; in 2026, with two cameras, only the hot one. Thirty-one of the cameras belong to volunteers of the Eclipse
  Megamovie projects, and their photographs were not used to make the recipe.
- No special filter is needed. RAW files already on your disk may do, if the radius of the Sun is about 300 pixels or more.
- **More cameras generally give a better map.** With one camera the best verdict is `CANDIDATE`, because another one has to
  confirm it. In 2017 the likeness with the satellite went from 0.3 with one camera to 0.6 with twenty-one.
  [How to add yours](#more-cameras-better-maps).
- `python -m ael colour` makes the maps from your photographs and says whether they hold: `PASS`, `CANDIDATE`,
  `NOT SEEN` or `NOT JUDGED`.

![Two rows of rings: brightness, colour of nine cameras, satellite](images/colour_2024.jpg)

*8 April 2024. Left, the brightness of the corona, filtered. Centre, the colour of nine of the ten volunteers' cameras of the
table ([why nine](#data-and-credits)). Right, the satellite images after the same treatment: SDO/AIA up to 1.27 solar radii
and GOES/SUVI from there to 1.60. The tints are only labels: orange for the hot iron, which is measured in the green light,
and blue for the cool iron, which is measured in the red. Bright means more than the brightness explains; dark, less. The
notches on the inner edge are prominences, left out. Solar north is up. The figures show detail from 0.5° to 6° along the
circle; the tests use 0.5° to 3°. Satellite images were used to find the solar north, from the white light alone; no
satellite image is part of the colour maps. Photographs: volunteers of Eclipse Megamovie 2024. Figure:
[CC BY-SA 4.0](#data-and-credits).*

## Where the colour comes from

Most of the light of the corona is sunlight scattered by electrons and by dust, and it is nearly white. A small part is
light of its own. Iron that has lost thirteen electrons (Fe XIV) shines in the green, at 530.3 nm, and it exists where
the plasma is near 2 million degrees. Iron that has lost nine (Fe X) shines in the red, at 637.4 nm, near 1 million.
Expeditions photograph these lines with filters about a nanometre wide. A colour camera collects some hundred nanometres
in each channel, so the line is drowned: the part of the light that follows the satellites is 0.005 to 0.03 % in the
camera's own colours.

It can still be found, for two reasons. The line falls mostly in one colour, while white light falls in the three. And
eclipse photographs collect a great deal of light: tens of frames, each with thousands of electrons per pixel.

The colours also change a little with brightness for reasons that have nothing to do with iron: the lens, the air and the
sensor do not treat red, green and blue alike. That part is what this page calls "what the brightness explains", and it is
removed first.

## What was found

Each map was compared with what a satellite photographed during the same eclipse: within about a quarter of an hour in 2026,
within about half an hour in 2024, and in 2017 with the median of five images taken over the hour and a half in which the
shadow crossed the United States. The comparison was made first in the true position and then in 2,801 wrong ones: every
rotation of 10° or more, in steps of 0.25°, and every mirror image.

- **Likeness** is a correlation ranging from −1 to +1. Negative values indicate opposite patterns; 0, nothing in common; 1,
  identical patterns.
- **σ** is the likeness in the true position divided by the usual size of the likeness in the wrong ones. It is a ratio, not
  a probability.
- "Another eclipse" is the same test with the same satellite channel on a different date, and should give nothing.
- "Half against half" compares two groups of cameras with none in common, except in 2017 (see under the table).

| Eclipse and cameras | Iron | Distance (solar radii) | Satellite | Likeness | σ | Another eclipse, σ | Half against half, σ | Verdict |
|---|---|---|---|---:|---:|---:|---:|---|
| 2017, 21 cameras of volunteers | hot | 1.10–1.27 | SDO/AIA 211 Å | 0.63 | **8.4** | 0.4 | 12.9 | PASS |
| | cool | 1.10–1.27 | SDO/AIA 171 Å | 0.63 | **9.5** | 0.1 | 12.3 | PASS |
| 2024, 10 cameras of volunteers | hot | 1.10–1.27 | SDO/AIA 211 Å | 0.70 | **10.3** | −1.0 | 13.3 | PASS |
| | hot | 1.27–1.60 | GOES/SUVI 284 Å | 0.53 | **10.5** | 1.1 | 13.9 | PASS |
| | cool | 1.10–1.27 | SDO/AIA 171 Å | 0.47 | **7.5** | 2.0 | 11.6 | PASS |
| | cool | 1.27–1.60 | GOES/SUVI 171 Å | 0.39 | **6.9** | 1.3 | 11.1 | PASS |
| 2026, 2 of the author | hot | 1.10–1.27 | SDO/AIA 211 Å | 0.47 | **8.9** | 1.4 | 5.9 | PASS |
| | hot | 1.27–1.60 | GOES/SUVI 284 Å | 0.36 | **7.7** | 0.3 | 3.7 | CANDIDATE |
| | cool | 1.10–1.27 | SDO/AIA 171 Å | 0.19 | 3.7 | 0.5 | 7.0 | NOT SEEN |
| | cool | 1.27–1.60 | GOES/SUVI 171 Å | 0.10 | 1.9 | 0.1 | 5.8 | NOT SEEN |

The 21 cameras of 2017 gave 22 sets of photographs, and the table has all of them. Two sets are the two parts of one
totality taken by the same camera. The serial numbers in the RAW files showed it on 25 December, after the run, and in the
table each set falls in a different half. Without either of the two the verdicts are the same: 8.4 and 9.4σ against the
satellite, and 13.0 and 12.2σ half against half.

![Two rows of rings for 2017: brightness, colour of 21 cameras, SDO](images/colour_2017.jpg)

*21 August 2017, from 1.10 to 1.27 solar radii: brightness, colour of 21 volunteers' cameras, and SDO/AIA after the same
treatment. Top, hot iron; bottom, cool iron.*

A `PASS` needs 5σ against the satellite with the best fit within 1° of the true position, less than 3σ against another
eclipse, 5σ between the two halves of the cameras, 3σ for each half alone against the satellite, and more than twice
what brightness alone can fake (below). The cool iron also needs 3σ for the red without the green (below).

**The 2026 rows depend a little on the stack.** They come from the author's own stacks. The photographs of the same two
cameras were stacked again with this library only: the refractor with `ael stack`, and the telephoto lens with the engine of
the PixInsight and Photoshop connectors, which used 13 frames where the author's stack has 21. The hot iron then follows the
satellite at 7.8σ near the Sun and 8.8σ in the outer ring, and the two cameras agree in both (5.2 and 5.7σ), which would make
the outer ring a `PASS`. The table keeps the lower verdict. The cool iron does not come out either way.

Three more results come from the research scripts and not from the command. In 2017 the cool iron also follows the SWAP
telescope of ESA's PROBA-2 from 1.27 to 1.60 solar radii (5.5σ). In 2024 both maps go on from 1.62 to 2.00 solar radii,
where only the corners of the SUVI image reach: 8.5σ for the hot iron and 5.9σ for the cool.

### How it was checked

- **The rule came first.** The recipe was made with the 2026 photographs and with three other cameras that the author used in
  2024. Then it was frozen, with its thresholds, before any volunteer photograph was downloaded. The cameras of 2017 and 2024
  in the table were chosen from the catalogues of the project and measured in a single run. They are the independent test;
  the 2026 rows are not, because the recipe grew on them. The test of the cool iron was written after the hot iron of 2017
  had been seen, and before the cool one was computed. The table repeats that run with the published command, after one
  correction found in review and with fewer satellite images; [the numbers of both](VALIDATION_1.7.0.md#4-results) give the
  same verdicts.
- **The north was found without the colour.** In 2017 and in 2024, one stack was turned until its *brightness* matched the
  images of SDO, and the others followed it in white light. In 2026 the north comes from the stars in the photographs. The
  motion of the Moon in front of the corona, which needs no satellite, gives the same north: a difference of 0.6 ± 0.4° in
  2017 and of 0.3° in 2024.
- **White light decides who enters.** A camera counts when it covers the ring and shows the same white-light detail as the
  others. No colour is looked at before that. In 2017, 24 sets of photographs were chosen: one could not be read, and one did
  not pass.
- **Camera by camera.** For the hot iron near the Sun, the ten cameras of 2024 follow the satellite one by one (5.7 to
  10.5σ), and so do 18 of the 21 of 2017. For the cool iron, 5 of 10 and 18 of 21 reach 5σ alone. The likeness is positive
  in all of them.
- **The cool iron is not the hot one upside down.** The cool map is the red without a part of the green, so it could look
  like the cool satellite only by being the opposite of the hot one. The red was measured again with no green in the colour
  or in the brightness: it follows the satellite of the cool iron at 8.7σ in 2017 and at 7.7 and 6.7σ in 2024. Against the
  satellite of the hot iron it is negative (−4.6, −0.6 and −1.8σ). Then, out of each camera was taken everything that
  resembles the hot iron of the satellite or of the other cameras. What is left still follows the cool iron: 5.2σ in 2017,
  and 5.4 and 6.2σ in 2024. In simulations with hot iron only, the false likeness is at most 0.24 where the real one is 0.63
  (2017), and 0.14 where it is 0.47 (2024). With only five of the ten cameras of 2024, though, a test like this gives from
  2.7 to 6.9σ near the Sun, depending on which five. **The cool iron is well supported, but less firmly than the hot one.**
- **Other dates.** Instead of turning the satellite image, the maps near the Sun were compared with the images of 39 and 40
  other dates. No other date comes close: at most 0.23 where the true one gives 0.63 (2017), and 0.15 where it gives 0.70
  (2024) for the hot iron; 0.15 for 0.63 and 0.14 for 0.47 for the cool.
- **False colours.** The recipe was run on colours made up from the brightness alone, with a random tone curve and vignetting
  for each channel and with the displacements between channels measured in the real cameras. In the rows that pass or are
  candidates their best likeness with a satellite is 0.04 to 0.10, against 0.36 to 0.70 for the real one. In the cool iron of
  2026 it is 0.17 of 0.19: brightness alone could give it.
- **Defects that every camera shares**, always in the same direction: light of the sky, reddish light of the dust, one colour
  less sharp than another, steps between exposures. In simulations, one by one and all together, they give the hot iron a false
  likeness of 0.16 at most where the real one is 0.63 (2017), and 0.10 where it is 0.70 (2024). For the cool iron it is 0.09 at most.
- **A second analysis.** The recipe was written with AI coding agents. Another agent wrote its own analysis of the 2017
  photographs without opening it: 8.7σ for the hot iron and 9.4σ for the cool. It started from the same stacks and did not
  read the RAW files again. It knew what was being claimed, so it was independent but not blind. In its strictest variant,
  which compares only points of the same brightness, the likeness of the cool iron fell to 0.32, which chance alone reaches
  about one time in twenty.
- **Two cameras can agree and be wrong.** Brightness alone can make the two cameras of 2026 resemble one another up to 0.28,
  and their real likeness in the hot iron near the Sun is 0.22. In the cool iron they agree at 7.0σ on a pattern that the
  satellite does not show. Their agreement proves nothing by itself: for 2026 the evidence is the satellite, and each camera
  has to follow it on its own.

### What did not work

- The 2026 map was tested against images of the green line itself, taken by the ASPIICS coronagraph of ESA's Proba-3 8 to
  13 hours before the eclipse. It gave 4.8 and 4.5σ where 5 had been asked for: **not passed**.
- A third camera, lent by another photographer, was added to the two of 2026. It had been modified for astronomy, the radius of
  the Sun was 160 pixels and there were nine frames. Its own map did not pass and the sum did not improve. Any of the three
  things can be the cause.
- The cool iron of 2026 does not come out. Two cameras are few, totality lasted 105 seconds and the Sun was 9° high.

## What the maps do not say

- They do not give a temperature. They show where there is more hot iron, or more cool iron, than the brightness explains. How
  much light a line gives also depends on the density of the plasma and on how much iron it has.
- A colour camera cannot identify a spectral line. That the green residue is Fe XIV and the red one Fe X is a deduction: their
  maps follow the satellite images of plasma at those temperatures (likeness 0.4 to 0.7), and do not follow those of another
  date. The satellites do not photograph the same ions in every case: the 171 Å channels see mostly Fe IX, and SUVI 284 Å
  sees Fe XV.
- The two maps are not independent of one another. Each has a part of the other colour taken out.
- The maps that are tested only hold detail between about 0.5° and 3° along the circle, and those of the figures up to 6°.
  Whether a whole streamer is hotter than its neighbour is lost with the brightness.
- Miloslav Druckmüller, who has photographed the green line at many eclipses, [warns](http://www.zam.fme.vutbr.cz/~druck/eclipse/Ecl2023a/Fe_XIV/0-info.htm)
  that with a filter wider than about 5 nm the image is nearly identical to white light. That is so, and it is why the
  brightness has to be removed first and the remainder tested against something else.
- None of this has been peer-reviewed.

## More cameras, better maps

![Rings of one camera, three cameras, nine cameras and the satellites](images/colour_more_cameras.jpg)

*One, three and nine cameras of 2024 next to the satellite images after the same treatment. Of the nine single cameras, and of
25 groups of three drawn at random, the one with the middle likeness is shown, so the cameras of the top row are not those of
the bottom row. Top, hot iron; bottom, cool iron. Photographs: volunteers of Eclipse Megamovie 2024. Figure:
[CC BY-SA 4.0](#data-and-credits).*

Combining more cameras generally improves the map, although individual cameras can make it worse. This was measured by
drawing groups of cameras at random (for 2017, with one set of photographs per camera):

| Likeness with the satellite, 1.10–1.27 solar radii | 1 camera | 2 | 3 | 5 | 10 | 21 |
|---|---:|---:|---:|---:|---:|---:|
| 2017, hot iron | 0.34 | 0.42 | 0.50 | 0.55 | 0.59 | 0.63 |
| 2017, cool iron | 0.30 | 0.38 | 0.44 | 0.52 | 0.58 | 0.63 |
| 2024, hot iron | 0.49 | 0.63 | 0.63 | 0.67 | 0.70 | |
| 2024, cool iron | 0.24 | 0.33 | 0.35 | 0.41 | 0.47 | |

Alone, half of the cameras of 2024 reach 5σ in the cool iron near the Sun; every pair that was drawn does. Farther out the
difference is larger. Between 1.62 and 2.00 solar radii, two single cameras hardly agree on the hot iron (0.09), two groups of
three agree a little (0.27), and two groups of five agree clearly (0.38, 10.0σ). At that distance the photographs see the whole
circle, and the satellites used here see less than half of it.

**So better maps can be made together than anyone can make alone.** What more cameras could bring:

- **2026.** Another good camera could settle the outer ring, and the cool iron needs several. Photographs taken with a higher
  Sun, as in Iceland, would be worth the most.
- **Farther from the Sun.** With ten cameras the 2024 map reaches 2.0 solar radii. The largest group tested here has
  twenty-one.
- **Time.** The shadow took an hour and a half to cross the United States in 2017. Groups of cameras along the path could
  show whether the hot and the cool iron change places in that time. This has not been tried.
- **2 August 2027.** Totality will last up to 6 minutes and 23 seconds, with a high Sun over North Africa. See
  [how to photograph it](#how-to-photograph-it-in-2027).

**If you photographed 2017, you can add your camera today.** Download the [measurements of the 21
cameras](https://github.com/PeterWar/Agentic-Eclipse-Library/releases/download/v1.7.0/ael_colour_measurements_2017.zip) (97
MB; CC0 1.0, not MIT) and unzip them. Run `sh get_satellites.sh`, add your camera to the list in `recipe_2017.json` and run
`python -m ael colour --config recipe_2017.json --out my_result/` in that folder. Your camera is compared with the others in
white light, and the result gives the likeness and the σ of the new sum, to compare with the 2017 rows of the first table.

**If you photographed 2024 or 2026**, [send your measurement](#share-your-measurement). That of 2026 can be added to the
author's two. The measurements of the ten cameras of 2024 are not in the release, because [the licence of those photographs
has to be confirmed first](#data-and-credits).

To take part you do not need to publish your photographs. The command writes a small file for each camera (about 4.5 MB) with
the corona between 1.035 and 2.2 solar radii, unrolled and smoothed. **From that file anyone can rebuild a soft colour picture
of your inner corona**, without its finest detail and without the rest of the frame. It carries no RAW file, place, time or
name, except what you choose to write. A result of `NOT SEEN` is also useful.

## With your own photographs

**If you do not program**, open this library with a coding agent (Claude Code, Codex or similar) as explained in
[Start here](../README.md#start-here-your-own-eclipse-photos), tell it where your RAW files are and ask for the skill
[`corona-colour`](../skills/corona-colour/SKILL.md). It does the steps below and asks you before it downloads or sends
anything.

**By hand** you need Python 3.10 or later. From a copy of this repository, run `pip install -e ".[raw]"`. Then:

1. **Stack each camera on its own**, from the RAW files and in linear light: with `python -m ael stack`
   ([guide](DEVELOP.md)), or with the PixInsight or Photoshop connector, which finds everything by itself and leaves a linear
   master. Use the linear result as it is, before any curve, saturation, noise reduction or detail filter. JPEG files were
   not tested, and the command refuses them: one step of their 8 bits is more than ten times this signal. Do not mix two
   cameras in one stack: here they check one another. Two stacks from the same camera are one camera, not two, also when the
   photographs are different.
2. **Write where the Sun is**: `geometry.json` from the stack, with celestial north in `north_deg`, and the time of
   totality in UTC. `north_deg` is the direction of celestial north in your picture, in degrees clockwise from the top: 0 when
   north is up, 45 when it points to the upper right corner. The command works out the solar north from it and from the time.
   A connector leaves `geometry.json` in the folder `details/` with `north_deg` at 0, which there means unknown: take the north
   from the stars, or from the outer corona of a coronagraph (skill
   [`coronagraph-comparison`](../skills/coronagraph-comparison/SKILL.md)). One camera with a known north is enough: the
   command says by how many degrees the others are turned from it, from the white light alone. Correct their `north_deg`
   and run it again. That is how the 2026 stacks of this library were oriented.
3. **Download the satellite images** of those minutes. They are free. SDO images begin in May 2010 and those of SUVI in 2019;
   for an older eclipse, cameras can only be compared with one another.

   | Satellite | What to take | Where |
   |---|---|---|
   | SDO/AIA, 211 Å (hot) and 171 Å (cool), complete up to 1.26 to 1.30 solar radii, depending on the date | three or more images around totality, even minutes | `http://jsoc.stanford.edu/data/aia/synoptic/YYYY/MM/DD/HHH00/AIAYYYYMMDD_HHMM_0211.fits` (folder `H1800` for 18 h UTC); about a week after the date |
   | GOES/SUVI, 284 Å (hot) and 171 Å (cool), complete up to 1.60 | three or more level-2 composites | [NOAA archive](https://archive.data.noaa.gov/satellite-spaceweather/index.html#GOES-R/), then the folders `GOES-16` (2019 to April 2025) or `GOES-19` (since February 2025), `SUVI`, `suvi-l2-ci284` or `suvi-l2-ci171`, year, month and day |

   Take also one image of each channel **on another date**, a year away or more: it is the control. If you only want to share
   your camera, skip this step and write `"satellites": []`.
4. **Write the recipe**: copy [`examples/colour_config_template.json`](../examples/colour_config_template.json) as
   `my_recipe.json`, put your files in it, delete the example entries that you do not use (the friend's camera, `picture`) and
   run it (a few minutes; up to 6 GB of memory with large stacks):

   ```sh
   python -m ael colour --config my_recipe.json --out colour_run/
   ```

It writes `sheet_hot.png` and `sheet_cold.png` (brightness, colour and satellite side by side), `colour.json` with every
number of the test and what is missing for a `PASS`, the maps, and `painted.jpg` if you give it a finished picture and at
least one ring is a `PASS` or a `CANDIDATE`.

| Verdict | Meaning |
|---|---|
| `PASS` | It follows the satellite, the cameras confirm one another and every control was made |
| `CANDIDATE` | It follows the satellite, but there is one camera only, the cameras do not confirm one another yet, one half of them alone or the red without the green does not follow it, or a control is missing. Or the cameras agree and there is no satellite image |
| `NOT SEEN` | It does not follow the satellite, it also follows that of another eclipse, or brightness alone could give half of it or more. Or there is no satellite image and the cameras do not agree |
| `NOT JUDGED` | Nothing to compare with, or no camera passed the white-light gate |

**When it is not seen**, look in this order: the section `white_light` of `colour_run/colour.json` (when a camera fits the
others best turned or mirrored, its north or its mirror state is wrong); a channel that burns between 1.1 and 1.6 solar radii;
noise reduction or lossy files; and too little light. To know whether your processing keeps the signal, put a known one in with
`ael.colour.inject` and look for it at the angle where you put it. **Never move a threshold to pass.**

## How to photograph it in 2027

- RAW, no filter during totality, the camera as it comes.
- A solar radius of about 300 pixels or more on the sensor: 300 mm of focal length with pixels of 4.5 µm. Of the two smaller
  images tried here, one with 208 pixels showed the hot iron and one with 160 pixels did not.
- **Light counts more than anything.** What matters lies between 1.1 and 1.6 solar radii. Find the exposures that show it
  bright without burning red, green or blue, and repeat them as many times as totality allows, at the base ISO. The usual
  ladder of exposures serves; it is the middle ones that are worth repeating.
- Follow the Sun, focus on the limb, and leave the camera as it is during totality: same orientation, same focus.
- Set the clock to UTC and write down the place. North and time come from there.
- Take flats and darks the same day.
- Ask a friend with a camera of another make to do the same.

## How the recipe works

`ael/colour.py` does the following, without looking at any satellite until step 6:

1. It samples red, green and blue around the Sun every 0.25° and every 0.004 solar radii, with the same smoothing for
   the three. Prominences and chromosphere, which are red with hydrogen, are left out.
2. It brings red and blue on top of the green: four numbers per channel for the whole corona (displacement north and
   east, scale, blur), fitted with the photograph's own light. When the Sun is low the air separates the colours; in the
   2026 photographs, by about 0.7 pixels in the refractor and 0.4 in the telephoto lens.
3. It keeps the detail between 0.5° and 3° along each circle.
4. Circle by circle, it removes from the colour differences everything that the green brightness explains: any curve, its
   slopes and its curvatures.
5. **Hot** is what remains of green − blue without what red − blue also has. **Cool** is the opposite. Several cameras
   are added, each with the weight of its noise, and what the mean brightness explains is removed again from the sum.
6. It compares the result with the satellite, treated with the same steps, in the true position and in all the wrong ones.

The band, the mask, the terms and the other thresholds are the frozen ones. Three conditions were added after the freeze, and
all of them make a pass harder: more than twice what false colours give, each half of the cameras alone, and the red without
the green. One step was corrected: the sum used the brightness of the first camera of the list, so the order of the cameras
changed the result a little; it now uses the mean of all.

## Share your measurement

Write `"share": true` in the recipe. The folder `measurements/` gets one file per camera. Besides the format, the version of
the library and the grid, its text holds only what you put in `about`: eclipse, camera, optics, whether it was modified,
number of frames, exposures, author, licence and a note. Look at it before you send it:

```python
from ael.colour import load_measurement
light, meta = load_measurement("colour_run/measurements/my camera.npz"); print(meta)
```

Then open an [issue](https://github.com/PeterWar/Agentic-Eclipse-Library/issues/new?template=colour_measurement.md) (you need
a free GitHub account) with the file inside a `.zip`, or with the lines that the command printed if you prefer to keep the
file. Say under which licence you share it, CC0 1.0 if you want everybody to be able to add it, and how you want to be
credited. Anyone can then add measurements of the same eclipse to a recipe with
`{"name": "a friend's camera", "measurement": "friend.npz"}`.

## Previous work

- **C. W. Allen** (1954) estimated that all the emission lines together add about 1 % to the light of the corona.
- **Hana Druckmüllerová** (2009) and **Karel Martišek and Hana Druckmüllerová** ([2011](https://doi.org/10.1088/0067-0049/197/2/23))
  showed that Fe XIV can be extracted from pictures taken with ordinary colour cameras. They worked on the eclipse of
  2008, fitted the colours to an image taken through a narrow filter, and found it reliable up to about 0.2 solar radii
  from the limb.
- **Miloslav Druckmüller** showed the green of Fe XIV in the colour of an ordinary camera at the eclipse of
  [2008](http://www.zam.fme.vutbr.cz/~druck/Eclipse/Ecl2008m/Tse2008_1000_hic1/0-info.htm), and found that it matched images
  taken through narrow filters. With photographs by **Andreas Möller** he showed both Fe XIV in green and Fe X in red at that of
  [2020](http://www.zam.fme.vutbr.cz/~druck/eclipse/Ecl2020a/Tse2020_400mm_FeX_FeXIV/0-info.htm): he subtracted the light of
  the sky and raised the colour saturation about 400 times. He calls that information approximate and qualitative.
- **Alessandro Bemporad** ([2020](https://doi.org/10.3847/1538-4357/abc482)) studied the colour channels of an ordinary
  camera in 2017 and showed that most of the differences between them come from the position of the pixels. That is the
  reason for step 2.
- **Shadia Habbal, Miloslav Druckmüller, Benjamin Boe** and colleagues have mapped the temperature of the corona at many
  eclipses with narrow filters ([2011](https://arxiv.org/abs/1108.2323), [2025](https://arxiv.org/abs/2512.01068)). Their
  maps go farther from the Sun and separate more ions.

What this version adds is a test of both irons against satellites that anyone can repeat, the sum of many cameras, and the
same recipe at three eclipses. If you know of earlier work that should be listed here, please open an issue.

## Data and credits

- 2017 photographs: volunteers of the [Eclipse Megamovie 2017](https://2017.eclipsemegamovie.org/) project. Every RAW file
  used carries "CC0 1.0 (Public Domain Dedication)" in its metadata, and the
  [page of the dataset](https://www.kaggle.com/datasets/eclipse-megamovie/eclipse-megamovie) gives the same licence. Hudson,
  Peticolas and colleagues describe the archive: [arXiv:2207.13704](https://arxiv.org/abs/2207.13704).
- 2024 photographs: volunteers of the Eclipse Megamovie 2024 project ([names of the
  participants](https://eclipsemegamovie.org/data-and-attribution)). The [questions page](https://eclipsemegamovie.org/faq)
  of the project gives the data under CC0. The FITS copies that the project made of the same frames (level 2) and its
  combined images (level 3) carry CC BY-SA 4.0 in their headers. The RAW files of one of the ten cameras say "All rights
  reserved" in the copyright line that the camera wrote. Until the licence is confirmed, the release has no measurement of
  2024. That camera is in the tables and not in the figures, which show the other nine: [the numbers without
  it](VALIDATION_1.7.0.md#9-repeat-it). The measurements were made from the RAW files (level 1); only dates, exposures and
  camera models were read from the FITS headers.
- SDO/AIA images: courtesy of NASA/SDO and the AIA, EVE, and HMI science teams. They are the reduced synoptic FITS files
  (1024 × 1024 pixels) of [JSOC](http://jsoc.stanford.edu/JSOC_Data_Policy.html), CC0 1.0.
- GOES/SUVI images: Darnel, Jonathan; Seaton, Daniel; Hsu, Vicki (2018): GOES-R Series Level 2 Solar Ultraviolet Imager (SUVI)
  Products. Composite images at 171 and 284 Å from GOES-16 (8 April 2024) and GOES-19 (12 August 2026). NOAA National Centers
  for Environmental Information. [doi:10.25921/D60Q-G238](https://doi.org/10.25921/D60Q-G238). NOAA asks not to redistribute
  the files, so the recipes link to them.
- ASPIICS images: courtesy of the Proba-3/ASPIICS consortium (ESA).
- SWAP is a project of the Centre Spatial de Liège and the Royal Observatory of Belgium, funded by the Belgian Federal
  Science Policy Office.
- The photograph at the top is © Pere Guerra Serra and the MIT licence of this repository does not cover it.
  `colour_2017.jpg` is under that licence. `colour_2024.jpg` and `colour_more_cameras.jpg` are by Pere Guerra Serra, from
  photographs by the volunteers of Eclipse Megamovie 2024, stacked, filtered and tinted, and are shared under [CC BY-SA
  4.0](https://creativecommons.org/licenses/by-sa/4.0/). The measurements of the 21 cameras of 2017 are CC0 1.0.

Eclipse Megamovie, its volunteers, NASA, NOAA, ESA and Stanford University took no part in this analysis and do not endorse it.

The validation results, their limitations and instructions for reproducing the 2017 measurements are in
[`VALIDATION_1.7.0.md`](VALIDATION_1.7.0.md).
