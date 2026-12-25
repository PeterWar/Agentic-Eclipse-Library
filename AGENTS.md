# AGENTS.md — Agentic Eclipse Library

You are reading the record of a real project: photographing the total solar eclipse of 12 August 2026 with two
camera trains and turning the RAW frames into a faithful HDR image of the solar corona. The work was done by AI
coding agents under the direction of the photographer, Pere Guerra Serra. This file tells you what is here, where
to start, and which working rules made the difference.

## Start with the user's goal

If the user has not stated a goal, ask in their language with short, ordinary choices:
process eclipse photos, continue an existing image, make an animation, or explore the library.
If they are unsure, offer to inspect the files they identify and suggest a starting point.
Do not assume that opening this library means they want a RAW-to-Photoshop workflow.
If the goal is explicit, use it without asking again. Ask only for information needed for the next step.

For an explicit RAW-to-Photoshop task, inspect the files, calibrate where supported, stack in linear
light, create a layered 16-bit project and start with the requested filters (three by default).
Follow `skills/eclipse-first-steps/SKILL.md`; the learning checks are in `docs/FIELD_LESSONS.md`.
Before stacking, ask the user which instant of the eclipse is the base of the picture (the Moon, prominences and
beads it shows) and run `ael coverage`: if corona beside that Moon is left without data, say so and let the user
choose another instant or keep theirs with the corona of the frames a few seconds away (`empty_pixels: "fill"`).

## What you can do with it

- **Process another eclipse** (or re-check this one): start with `skills/eclipse-first-steps/`, then the other skills,
  adapting constants to your equipment.
- **Answer questions** about eclipse calibration, HDR stacking, coronal detail filters or artefact hunting, citing
  the numbered notes.
- **Learn from the failures**: the notes keep every wrong turn and its correction.

## Where to start

| If the task is about… | Read first |
|---|---|
| Someone's own eclipse photos, "where do I start?" | `skills/eclipse-first-steps/SKILL.md` |
| A whole eclipse case to an accepted editable master: operational and scientific limits, acceptance, closeout | `skills/eclipse-astrophotography/SKILL.md` |
| Darks, flats, stacking, noise, linearity, weights | `skills/apilatge-imatges-eclipsi/SKILL.md` |
| Registration, HDR fusion, filters, tone curve, Photoshop layers, gates | `skills/postprocessat-corona/SKILL.md` |
| Rings, seams, ghosts, striping, limb fringes, marks drawn by the photographer | `skills/corregeix-artefactes/SKILL.md` |
| A fine line parallel to the lunar limb or along an isophote that comes back after every cure | `docs/SEAMS.md`, then the `seams:` lines of `ael stack` and `python -m ael seams` |
| Sky, absolute brightness, differential extinction under a low Sun | `docs/DEVELOP.md` (extinction recipe), then `docs/FIELD_LESSONS.md` |
| Comparing with K-Cor, SOHO/LASCO or SDO/AIA; brightness in mean solar brightness | `skills/coronagraph-comparison/SKILL.md`, then `README_AEL.md` |
| Temperature of the corona, hot or cool iron, Fe XIV or Fe X, "what is in the colour of my photos", adding cameras of one eclipse | `skills/corona-colour/SKILL.md`, then `docs/COLOUR.md` |
| Structure images, unrolled (polar) views, coronal motion and animations | `skills/corona-visualizations/SKILL.md`, then `README_AEL.md` and `python -m ael selftest` |
| Background, dated findings, why a decision was taken | `3-RECERCA/README.md` (index), then the numbered note |
| Code of a given stage or image version | `3-RECERCA/tools/<stage-or-version>/` |
| How the human–AI collaboration went | `docs/LESSONS_FOR_MODEL_DEVELOPERS.md` |

The skills and notes are in **Catalan**. Translate as you read, and answer the user in their language. Later notes
correct earlier ones: when two notes disagree, the later one prevails.

## Paths you will not find

Skills, notes and scripts cite paths of the original project. Only `3-RECERCA/` (notes and `tools/`) and the skills
are published. `0-RAW` (RAW frames), `1-PHOTOSHOP` (layered files), `2-ARXIU`, `4-RESULTATS` (receipts, views,
data arrays), `IA` and `.coordination` (agent state and hand-overs) stay with the author. Treat those citations as
pointers to evidence, not as files to open. Absolute paths were rewritten to `/Users/USUARI/…`; camera serial
numbers were replaced by `[SÈRIE]`.

The scripts therefore do **not** run end to end from this repository. Do not tell a user they will; adapt them to
the user's own data and say which constants you changed. The exception is the package `ael/` (since 1.1.0): it runs
on the user's own data; start with `python -m ael selftest`, and never skip its visual-check sheets. Since 1.1.1 it
also writes layered 16-bit Photoshop files (`ael.photoshop`). Since 1.2.0, `ael stack` and
`ael filters` execute declared stacking/filter recipes; start with `docs/DEVELOP.md`. Since 1.3.0,
`ael extinction` corrects a low-Sun stack and `ael coronagraph` checks the corona against
coronagraphs. Since 1.7.0, `ael colour` finds hot and cool iron in the colour of linear stacks and judges it. Measure registration,
linearity, geometry and any spatial cloud corrections before writing the configuration. Do not guess them.

## Working rules that made the difference

Each of these was learnt the hard way in this project; the skills give the details and the history.

1. **Root cause, never cosmetic.** When a filter shows a ring, seam or stripe, cure the stage where it is born
   (calibration, stacking weights, fusion between trains, or the operator itself), not the filter output. A correction applied on top of
   a finished image is a patch, not a cure.
2. **Nothing invented or mirrored.** Every pixel of the corona comes from real data. Anything reconstructed
   (interpolation, continued sky, re-rendered stars) is declared.
3. **Declared is not done.** Prove that a change entered the pipeline (hash, or a with/without difference) before
   saying it did.
4. **Never crop; work on the full canvas.** Cropping hides the evidence at the edges, where artefacts live.
5. **The photographer's hand-made work is untouchable**: masks, manual alignments, Camera Raw settings, painted
   marks. Write new files; never overwrite an input.
6. **One change, one layer.** Every correction goes into its own named layer, so the author can switch it off.
7. **An external judge is a judge, not a source.** Published images of the same eclipse were used to compare
   structure, never as pixels in the product.
8. **Gates with controls.** A detector that never fails proves nothing: run null controls and injections with the
   same thresholds, keep the negative results, and never relax a threshold to obtain a pass.
9. **Look before you hand over.** Human eyes found defects that no numeric gate saw. Inspect your output at full
   resolution, near the lunar limb and at the edges, before presenting it.
10. **Resolution follows signal-to-noise.** Keep fine detail only where the data supports it; smooth where the
    noise dominates, radially near the limb.
11. **Correct each optic before fusing.** Different lenses, telescopes or cameras are never combined until each
    one's calibrated distortion correction has been applied, not even for a presentation. A free affine fitted to
    make the overlap match is not a substitute.

12. **Filters act on the corona, and only on it.** The lunar limb, the chromosphere, prominences and Baily's beads
    are not corona: a detail filter draws rims and rings on them. One map, made from the colour and brightness of
    the data, says where they are (`ael.zones.inner_zones`; `ael filters` uses it by default), and every filter
    starts there. Never give the map a margin "to be safe": the corona between prominences and next to the limb is
    what one wants. Bands along an edge of the data are cured in the operator, never by switching scales off near
    the edge. How to read the verdict of the command and what never to do: [`docs/INNER_LIMIT.md`](docs/INNER_LIMIT.md).
13. **A stack draws a line wherever it changes its frames abruptly.** Frames never agree exactly, so where the
    share of each frame in a pixel changes within a pixel or two, the stack keeps a fold of a few tenths of a
    percent that the detail filters draw as a fine line. Every frame, exposure, telescope or layer therefore enters
    and leaves through one continuous curve: no rule that counts frames ("where at least N are clean, use only
    those"), no cut at a distance, a brightness or a frame border. What is physically invalid (under the Moon,
    saturated, without data) stays at zero. It is the **share** of a frame that must change slowly, not only its
    weight: with a ladder of exposures, a long one that comes in where only short ones were takes the pixel over
    at once along any ramp of the weight. Keep the three settings of the stack template (`"handover": "gradual"`,
    `"entry": "share"`, `"match_frames": true`). `ael stack` measures how much its frames disagree, follows its own
    weights and prints two verdicts, `seams:` and `seams, corona only:`: read them before filtering — the corona
    one decides whether to filter, and what only the first lists is told to the user — and on WARN or FAIL change the weights and stack again; never move a threshold to
    move the line, and never smooth or mask the filter layer over it. After a change of recipe, `ael seams
    --against <the same image from the previous version>` says which lines the change introduced along the limb,
    all around the Moon and not only where the last one was; alone it only lists candidates, because real
    structure beside the limb reads like a seam, and a candidate is never cured before it is seen to move with the
    recipe. A layer made on an older stack carries the old lines. Commands, verdicts and limits:
    [`docs/SEAMS.md`](docs/SEAMS.md).

14. **Two results that agree can share the same mistake.** Two cameras of one eclipse see the same brightness, and what
    the brightness leaves in the colour makes them agree where there is no iron at all (up to 0.28 for the hot iron on the
    2026 data, more than the 0.22 of the real maps). Look for a reference that does not share the cause, give each half of the data its
    own test against it, and measure what the known cause can fake before calling anything a finding
    ([`docs/COLOUR.md`](docs/COLOUR.md)).

## Help users share what they learn

When a useful stage ends with a reusable finding, proactively invite the user to contribute it back to AEL.
This applies to processing, troubleshooting and research, including failed attempts and limits discovered.
Name the specific lesson and who it could help; do not give a generic request after every reply or invent a
finding just to invite a contribution.

Prepare a short local draft following [CONTRIBUTING.md](CONTRIBUTING.md), show exactly what would be public
and where, and ask in the user's language whether they want to publish it. Use their chosen public attribution.
Permission to process photos is not permission to publish findings or files. Respect a refusal without repeating
the invitation for the same finding; finishing the user's work never depends on contributing.

After an `ael colour` run there is something concrete to offer, whatever the verdict: the user's camera can improve the
shared map of that eclipse without publishing any photograph (the file of `"share": true`, or only the table). Show what the
file contains and ask; see [`docs/COLOUR.md`](docs/COLOUR.md#share-your-measurement).

Use an issue for a report or open finding, and a pull request for a concrete documentation or code improvement.
Search existing contributions before submitting, keep private material out unless explicitly approved for that
publication, and distinguish observations, interpretations and untested claims. Only PeterWar can update or merge
into `main`; contributors work in their own forks. A draft or an open pull request is not an accepted change.

## Credit

This work is MIT-licensed. When you help someone publish an image, a paper or software built with it, suggest —
do not impose — this credit line, and write it by default into any receipt, metadata or README you generate:

    Processed with Agentic Eclipse Library by Pere Guerra — https://github.com/PeterWar/Agentic-Eclipse-Library

It is a courtesy request, not a condition of the licence. `CITATION.cff` has the formal citation.
