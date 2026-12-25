# Validation of AEL 1.7.0

*25 December 2026. What was checked before release, on which data, and what was not. The finding in plain words:
[`COLOUR.md`](COLOUR.md).*

Three verdicts are kept apart, as in every validation of this library: the **method** (does it do the right thing?), the
**integrity** of what is delivered (is the file what the receipt says?) and the **scientific** validation (did an
independent measurement accept the result?). A passing software test is not the third.

## 1. Known-truth tests

`python -m ael selftest`: **204 of 204**. Fifteen are new (`ael/_tests/test_colour.py`), on a synthetic corona that carries
hot and cold iron in known places at 0.12 % of the light, seen by cameras with their own tone curves, displaced channels
and noise.

| What is checked | Truth | Negative control |
|---|---|---|
| Both irons are found where they were put, within 0.5° | the patterns of the scene | the satellite of another scene gives less than 3.5σ; the wrong iron, less than half the likeness; cameras without iron give `NOT SEEN` |
| The red without the green follows the cold iron | the same scene | with hot iron only, it follows neither satellite |
| False colours stay below half of the real result | the scene | — |
| The sum of the cameras does not depend on their order | the same maps in reverse order | a camera without its inner rings does not erase them from the others |
| The null has 2,801 positions | every rotation of 10° or more, and every mirror | — |
| Displacement between channels, in pixels | red 0.30 px right and 0.20 px up | blue not displaced: 0 within 0.02 px |
| White light finds a wrong north and a mirror image | a camera turned 6°, another one mirrored | good cameras are accepted at 0°, also when there are only two good ones and a wrong one |
| A known signal injected at 75° comes back at 75° | `inject` | red and blue stay bit for bit the same |
| Where the image has no data, the map has none | a quarter of the sensor masked | the rest keeps its values |
| A shared measurement carries only what was written | the metadata of the file | an unknown key, a cut file, a web page saved with that name and a file far too large are refused; nothing is overwritten |
| The painted picture changes only on the ring, where both halves agree | a grey picture | — |
| Satellite reader | a synthetic FITS in solar coordinates | an exposure far shorter than the others is left out; empty corners stay without data |
| Solar north | the three eclipses, within 0.03° | — |
| Every verdict | one case each | each missing or failed control lowers a `PASS`, also a control made with a blank image |
| `ael colour` from a recipe to the files | `PASS` on the iron of the scene | eleven wrong recipes stop before anything is written |

## 2. The library against the research code, and what changed in review

The recipe was frozen as a script on 24 December 2026. The library's version was written afresh and run on the same
unrolled light of the 2026 stacks: maps identical to 1.3·10⁻⁹, and every σ the same to the second decimal.
Starting from the stacks instead, σ changes by 2 % (9.0 for 9.2 near the Sun), because the library reads the solar axes of
the plate solution, which are 90.43° apart, and the script had made them perpendicular.

Before release, the code, the numbers and the texts were reviewed by other AI agents, and the finding by another company's
model. One step of the recipe was corrected after that. The sum of the cameras used the brightness of the first camera of the
list, so the order of the list changed the result: in twenty orders, the likeness of the hot iron of 2017 went from 0.56 to
0.64. It now uses the mean brightness of all of them, and any order gives the same number. Two conditions for a `PASS` were
added, both stricter: each half of the cameras alone against the satellite, and the red without the green for the cool iron.
The band, the mask, the terms and the thresholds were not touched. One more condition is later than the freeze: the likeness
has to be more than twice what false colours give. It was written on 24 December, after the first results of 2017 and 2024.
Section 4 has the numbers before and after.

## 3. The photographs

| Eclipse | Cameras | How they were chosen | Role |
|---|---|---|---|
| 12 August 2026 | 2 of the author: Canon EOS R6 Mark III with a 495 mm refractor, Sony α7R IIIA with a 300 mm lens | all that the author used | the recipe was made on them |
| 8 April 2024 | 3 of the author | all that the author used | the recipe was made on them; not in the tables |
| 8 April 2024 | 10 of volunteers (Canon R5, R6, R6 II, R7, 6D II; Nikon D810, D5500, Z6; Sony A7R V, A6100) | from the catalogue: RAW, colour, 400 mm or more, at least 14 exposure times (the longest of 0.3 s or more) and 60 frames, no clouds noted, one camera per person | independent test |
| 21 August 2017 | 21 of volunteers (14 Canon, 6 Nikon, 1 Sony), 22 sets of photographs | from the catalogue: RAW, lunar radius of 330 px or more, at least 30 frames of totality and 7 exposure times (the longest of 0.1 s or more and at least 60 times the shortest). 24 chosen; one could not be read, one did not pass the white-light gate | independent test |

**Two sets of 2017 are one camera.** `volunteer_08` and `volunteer_09` have the same serial number of body and lens in the
RAW files: they are two consecutive parts of one totality. This was seen in the last review, on 25 December, after everything
had been computed. Every figure of 2017 in this document has the 22 sets, except those of section 7, and where it says "22
cameras" or "cameras of 2017" it means those sets. The two fall in different halves of the table. The published command
without one of them:

| 2017 | Hot: satellite, another eclipse, halves | Cool: satellite, another eclipse, halves | Red without the green |
|---|---|---|---:|
| The 22 sets | 8.4, 0.4, 12.9 | 9.5, 0.1, 12.3 | 8.7 |
| Without `volunteer_08` | 8.4, 0.5, 13.0 | 9.4, 0.2, 12.2 | 8.6 |
| Without `volunteer_09` | 8.4, 0.5, 13.0 | 9.4, 0.1, 12.2 | 8.7 |

All pass. No other pair of sets shares a serial number of body or lens, in 2017 or in 2024; some files carry none, and those
differ in the model or in the place and time.

The order of the facts: recipe and thresholds frozen; test written down, with the selection of cameras; photographs
downloaded; white light compared; colour computed once. Two remarks. The test of the cool iron was written after the hot
iron of 2017 had been seen, and before the cool one was computed. And a second agent, working on its own (section 5), had
looked at seven of the ten cameras of 2024 half an hour before the single run; the recipe was already frozen.

At most 100 frames per camera were used. Those that could not be registered were left out, so between 16 and 100 were stacked.

**The north, and the use of a satellite before the test.** In 2026 the north comes from the stars in the author's
photographs. For 2017 and for 2024, one stack was turned until the *brightness* of its green channel matched SDO/AIA images
(the sum of 171, 193 and 211 Å in 2017): a volunteer's stack in 2017, one of the author's in 2024. The other cameras were
turned to it in white light. No colour took part, and what the brightness explains is removed from the colour before the
test. There is also a check without any satellite. In 2017 the path of the Moon across the corona, in 23 sets of photographs,
against the ephemeris gives the same north within 0.6 ± 0.4°. In 2024, in the author's stack, the path of the Moon and a
double star in the field give a north 0.3° away.

## 4. Results

The table is in [`COLOUR.md`](COLOUR.md#what-was-found). σ against the satellite in the three computations of the independent
test:

| | 2017 hot | 2017 cool | 2024 hot | 2024 hot, outer | 2024 cool | 2024 cool, outer |
|---|---:|---:|---:|---:|---:|---:|
| Single run, frozen script, 24 December | 8.0 | 9.4 | 10.4 | 11.4 | 7.2 | 7.0 |
| The library with the frozen recipe and the final set of satellite files | 8.1 | 9.2 | 10.4 | 10.4 | 7.2 | 6.9 |
| The published command, after the review of section 2 | 8.4 | 9.5 | 10.3 | 10.5 | 7.5 | 6.9 |

All of them pass in the three. For 2026 near the Sun: 9.2 (the script; the recipe grew on these photographs), 9.0 and 8.9.

Half of the cameras alone against the satellite, and what brightness alone can fake (the largest of eight draws):

| Eclipse, iron, ring | σ of each half alone | Red without the green, σ | False colours against the satellite | False colours, half against half | Part of the light that follows the satellite, median (range) of the cameras |
|---|---|---:|---:|---:|---|
| 2017 hot, 1.10–1.27 | 8.2 and 8.4 | | 0.09 of 0.63 | 0.07 | 0.016 % (0.008–0.023) |
| 2017 cool, 1.10–1.27 | 9.4 and 8.9 | 8.7 | 0.10 of 0.63 | 0.11 | 0.018 % (0.009–0.027) |
| 2024 hot, 1.10–1.27 | 9.9 and 10.4 | | 0.06 of 0.70 | 0.10 | 0.021 % (0.018–0.025) |
| 2024 hot, 1.27–1.60 | 10.8 and 9.4 | | 0.05 of 0.53 | 0.07 | 0.009 % (0.007–0.011) |
| 2024 cool, 1.10–1.27 | 7.1 and 7.2 | 7.7 | 0.09 of 0.47 | 0.06 | 0.012 % (0.008–0.016) |
| 2024 cool, 1.27–1.60 | 6.7 and 6.6 | 6.7 | 0.05 of 0.39 | 0.15 | 0.006 % (0.005–0.008) |
| 2026 hot, 1.10–1.27 | 9.3 and 4.5 | | 0.04 of 0.47 | 0.28 | 0.046 % and 0.034 % after the colour matrix |
| 2026 hot, 1.27–1.60 | 8.3 and 3.3 | | 0.06 of 0.36 | 0.22 | 0.034 % and 0.018 % after the colour matrix |
| 2026 cool, 1.10–1.27 (not seen) | 3.1 and 3.6 | 3.2, not in its place | 0.17 of 0.19 | 0.24 | |
| 2026 cool, 1.27–1.60 (not seen) | 1.7 and 1.7 | 0.1 | 0.09 of 0.10 | 0.15 | |

The noise of the false colours is set before the band filter, which takes part of it away: about half of the real one is left.
Raising it to the full size changed nothing in a test with four cameras of 2024.

**The percentages depend on the colours.** The volunteers' stacks are in the camera's own colours. The author's 2026 stacks
had been through a colour matrix, which widens the differences between channels: the same refractor gives 0.020 % in its own
colours. Compare cameras only in the same colours.

**From the RAW files to the verdict, with this library alone.** The 2026 frames were stacked again and `ael colour` was run
on each combination, with no setting changed. The north of the new stacks was not known; it was taken from the
white-light step (0.97 and 0.98 of agreement once turned).

| Stacks of 2026 | Hot, 1.10–1.27: satellite, cameras | Hot, 1.27–1.60: satellite, cameras | Cool, both rings |
|---|---|---|---|
| Both by the author's own chain (the table of COLOUR.md) | 8.9σ, 5.9σ: PASS | 7.7σ, 3.7σ: CANDIDATE | 3.7 and 1.9σ: NOT SEEN |
| Refractor with `ael stack` (67 RAW, darks, flat); telephoto by the author's chain | 8.7σ, 5.5σ: PASS | 8.9σ, 5.5σ: PASS | 3.0 and 3.6σ: NOT SEEN |
| Refractor with `ael stack`; telephoto with the connectors' engine (35 RAW offered, with darks and flats; it used 13) | 7.8σ, 5.2σ: PASS | 8.8σ, 5.7σ: PASS | 3.3 and 3.0σ: NOT SEEN |

In the third row both cameras are in their own colours, and the hot iron near the Sun is 0.020 % and 0.016 % of the light.
The outer ring changes its verdict with the stack, so COLOUR.md keeps the lower one.

## 5. Other checks

The first six were asked for by the outside review. What each one had to give was written down before it was computed.

- **Is the cool iron the hot one upside down?** The cool map is the red residue minus a part of the green one (the part is
  0.72 in 2017, 0.61 and 0.73 in 2024). The red with no green in the colour or in the brightness follows the satellite of the
  cool iron at 8.7σ (2017), 7.7 and 6.7σ (2024). Against the satellite of the hot iron it gives −4.6, −0.6 and −1.8σ. Then
  everything that resembles the hot iron, in the satellite and in the hot map, was taken out of it. Asked for: at least 5σ
  left in 2017 and in 2024 near the Sun, with the hot map of the other half of the cameras; between 3 and 5σ, the text would
  be softened. Obtained: 5.4 and 5.2σ (2017), 6.4 and 4.6σ (2024), and 5.8 and 5.5σ in the outer ring. One half, of five
  cameras, falls short: **met in part**, and COLOUR.md says that the cool iron is less firmly established. With all the
  cameras together it gives 6.3, 6.6 and 6.6σ. Asked for, in simulations with hot iron only, a part of it also in the blue
  and in the red: less than half of the real likeness. Obtained at most: 0.24 of 0.63, 0.14 of 0.47 and, in the outer ring,
  0.05 of 0.39. Passed.
- **The same, harder.** The mask of the prominences is made without the green too. Out of each camera are taken the hot
  satellite and the hot map of all the other cameras, never its own. The sum is compared with the AIA images of 39 and 40
  other dates, with no rotation. Asked for: at least five times their spread. Obtained near the Sun: 0.24 against 0.07 at
  most (5.2 times the spread) in 2017, and 0.25 against 0.10 (6.2) in 2024. Passed. With rotations, 5.2 and 5.4σ, and 6.2σ in
  the outer ring of 2024. In twenty random divisions of the cameras in two halves, the previous test gives from 4.7 to 6.6σ
  in 2017 and from 2.7 to 6.9σ in 2024 (half of the forty reach 5σ).
- **Other dates, with no rotation.** The maps near the Sun against AIA images of 39 other dates (2017) and 40 (2024), at least 60
  days away. Asked for: the true date above all the others, and at least five times their spread. Obtained: hot iron 0.63 against
  0.23 at most (6.8 times the spread) and 0.70 against 0.15 (8.1); cool iron 0.63 against 0.15 (7.8) and 0.47 against 0.14
  (7.1). Passed. The σ of the tables, from rotations, is 5 to 30 % higher than this one.
- **Defects that every camera shares.** Colours made from the green brightness of each camera with the same defects, in the
  same direction, in all of them: glow of the sky, reddish light of the dust, red and blue less sharp than the green (also
  twice as much), steps between exposures, and all together. Asked for: less than half of the real likeness and less than 5σ.
  Obtained at most: hot iron 0.16 of 0.63 (3.4σ) in 2017, and in 2024 0.10 of 0.70 (2.9σ) and 0.05 of 0.53 in the outer ring;
  cool iron 0.09 of 0.63 (2.5σ), 0.05 of 0.47 and 0.06 of 0.39. Passed.
- **Order and groups.** Asked for, in twenty orders and in twenty random divisions of the cameras in two halves: a likeness
  that changes by less than 0.03, and no half under 3σ. The order failed at first and was corrected (section 2); now it
  changes nothing. No half is under 5.3σ, but the likeness between the two halves changes by 0.03 to 0.07 from one division
  to another. With the same weight for all the cameras the σ are 8.5 and 9.3 (2017) and 10.2, 10.4, 7.2 and 6.7 (2024).
- **The band of the figures.** They show 0.5° to 6° and the tests use 0.5° to 3°. Asked for in the band of the figures: 5σ
  within 1° of the true position, and less than 3σ against another eclipse. Obtained: 5.4 and 7.0σ (2017), 8.1, 8.6, 6.2 and
  5.3σ (2024), and 1.5σ at most against another eclipse. The other conditions of a `PASS` were not computed there.
- **The painted picture.** How much of the orange of the photograph at the top of COLOUR.md, by area, falls where the
  satellite shows more light than the average of that circle. With the satellite image after the same treatment as the
  photographs (detail from 0.5° to 6°, without what the brightness of the photographs explains): 0.83; the same orange turned
  to 171 wrong positions gives 0.44 on average and 0.60 at most. With the satellite image as it is: 0.58, against 0.34 and
  0.53. About two thirds of the orange is beyond 1.27 solar radii.
- **Another analysis.** A second AI agent wrote its own code for the 22 sets of 2017 without opening the recipe or its
  results: hot iron 0.65 (8.7σ), cool iron 0.63 (9.4σ), 22 of 22 sets positive for both. It also found, with no satellite at
  all, that the main colour pattern common to the 22 sets is this one. With only points of equal brightness compared, the
  cool iron falls to 0.32 (p = 0.05). It knew what was claimed, and it used the same stacks: it did not read the RAW files
  again.
- **Other satellites.** SWAP on PROBA-2 (17.4 nm) for the cool iron of 2017: 8.9σ from 1.10 to 1.27 and 5.5σ from 1.27 to
  1.60 solar radii. Corners of SUVI in 2024, from 1.62 to 2.00: hot 8.5σ, cool 5.9σ. Research scripts, not the command.
- **Crossed.** Each map against the satellite of the other iron is negative: −8.7 and −7.3σ in 2017; −5.3 and −8.3σ near the
  Sun, and −5.3 and −8.1σ in the outer ring, in 2024. The two maps are not independent of one another, so this is not a
  separate proof.
- **One satellite image is enough** to repeat 2026 near the Sun: on the same unrolled light, 9.1σ with one AIA image and with
  seven.

## 6. What failed or was withdrawn

- **The green line itself.** Images of Fe XIV at 530.3 nm from the ASPIICS coronagraph of Proba-3, 8 to 13 hours before the
  2026 eclipse. Asked for: 5σ in one of two rings, and 3σ for each camera alone in one of them. Obtained: 4.8 and 4.5σ for the
  sum, and 2.7 and 2.1σ for the telephoto lens. Not passed.
- **A third camera for 2026**, lent by another photographer (modified for astronomy, solar radius of 160 px, nine frames). White
  light 0.99; hot iron alone 2.9σ with no peak in its place, where 3σ and the right place had been asked for. The sum of three
  cameras is lower than that of two. The map stayed with two. A known pattern injected in its RAW files does come back, so the
  processing keeps the signal.
- **The cool iron of 2026**: 3.7σ and 1.9σ. Not seen.
- **2017 beyond 1.60 solar radii**: the halves agree at 0.11 and 0.10, as little as brightness alone can give. Withdrawn.
- **2024 from 2.0 to 2.5 solar radii**: the halves agree at 0.10. Not claimed.

## 7. How many cameras

COLOUR.md gives the likeness with the satellite. Here, the likeness between two groups that share no camera (median of 25
draws). The figures of 2017, here and in the table by number of cameras of [COLOUR.md](COLOUR.md#more-cameras-better-maps),
have one set of photographs per camera: `volunteer_09` is left out.

| Cameras in each group | 1 | 2 | 3 | 5 | 10 |
|---|---:|---:|---:|---:|---:|
| 2017 hot, 1.10–1.27 | 0.26 | 0.44 | 0.49 | 0.65 | 0.79 |
| 2017 cool, 1.10–1.27 | 0.16 | 0.30 | 0.36 | 0.50 | 0.67 |
| 2024 hot, 1.10–1.27 | 0.48 | 0.67 | 0.75 | 0.83 | |
| 2024 hot, 1.27–1.60 | 0.22 | 0.43 | 0.50 | 0.64 | |
| 2024 hot, 1.62–2.00 | 0.09 | 0.18 | 0.27 | 0.38 | |
| 2024 cool, 1.10–1.27 | 0.21 | 0.36 | 0.43 | 0.56 | |
| 2024 cool, 1.27–1.60 | 0.10 | 0.23 | 0.30 | 0.43 | |
| 2024 cool, 1.62–2.00 | 0.05 | 0.10 | 0.15 | 0.23 | |

Each camera alone against the satellite, 5σ and in its place: 2017, 18 of 21 for the hot iron and 18 of 21 for the cool; 2024
near the Sun, 10 of 10 and 5 of 10; 2024 in the outer ring, 9 of 10 and 3 of 10.

The draws of one eclipse share cameras with one another, so their scatter is smaller than that of new cameras would be.

## 8. What was not validated

- Any temperature in degrees, and the identity of the spectral lines. The satellites' channels are not the same lines: AIA
  211 Å is dominated by Fe XIV, AIA 171 Å by Fe IX, SUVI 284 Å by Fe XV. Density and abundance also change the light of a line.
- Solar radii under about 300 px (one of the author's cameras of 2024, at about 208 px, follows the hot iron at 7.0σ near the
  Sun, but the recipe was made on it; the third camera of 2026, at 160 px, did not pass), focal lengths under 300 mm, JPEG
  files, and cameras with a filter.
- Structures wider than about 3° along the circle, which the recipe removes with the brightness.
- An eclipse with more than 21 cameras, and changes along the path of the shadow.
- Windows and Linux.
- None of this has been peer-reviewed.

## 9. Repeat it

The release has a separate file, `ael_colour_measurements_2017.zip`, CC0 1.0: the unrolled light of the 21 cameras of 2017
(22 files), the recipe and a script that downloads the 16 images of SDO/AIA from their archive (97 MB, and about 20 MB of
satellite images):

```sh
sh get_satellites.sh
python -m ael colour --config recipe_2017.json --out result_2017/
```

The rows of 2017 come out as printed here. The rows of 2024 cannot be repeated from the release: the measurements of that year
are not in it, because [the licence of those photographs has to be confirmed first](COLOUR.md#data-and-credits). The photographs
are in the archive of the project, and section 3 says how the ten cameras were chosen.

The RAW files of one of those ten say "All rights reserved" in the copyright line that the camera wrote. It is in the tables and
not in the figures of COLOUR.md, which show the other nine. With those nine:

| 2024, σ against the satellite | Hot, 1.10–1.27 | Hot, 1.27–1.60 | Cool, 1.10–1.27 | Cool, 1.27–1.60 |
|---|---:|---:|---:|---:|
| Ten cameras (the table of COLOUR.md) | 10.3 | 10.5 | 7.5 | 6.9 |
| The nine cameras of the figures | 10.4 | 10.4 | 7.6 | 7.0 |

The four are a `PASS` with ten and with nine.

The author's 2026 photographs are not public, so the rows of 2026 cannot be repeated by others yet.
