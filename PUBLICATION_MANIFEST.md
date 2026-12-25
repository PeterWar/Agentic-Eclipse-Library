# What is in this repository, what is not, and why

Published on 30 September 2026 by decision of the author, Pere Guerra Serra. Version 1.1.0 (2 October 2026) adds the runnable
package `ael`, its tests, a fourth skill and research note 179. Version 1.1.1 (same day) adds the skill
`eclipse-first-steps`, which tells an agent how to lead a newcomer through their own photos, and `ael.photoshop`. Version
1.2.0 (3 October) adds `ael stack` and `ael filters`. Version 1.3.0 (13 October) adds `ael.extinction`, `ael.coronagraph`,
the skill `coronagraph-comparison`, research notes 180 and 185 and the code of five new research folders, and releases the
fixes prepared as 1.2.1. Version 1.3.1 (same day) adds the field report of issue #1 to the field lessons and two tests.
Version 1.3.2 (16 October) answers Chris Gilly's review of the draft of the paper *A Faithful Corona*: a new NRGF, Upsilon
for any RHEF layer, `docs/PAPER_AND_LIBRARY.md` and fifteen controls. Version 1.3.3 (18 October) adds the contribution of
Raúl Hussein (the skill `eclipse-astrophotography`, a three-camera case study and a correction to the field lessons) and rule
11 of `AGENTS.md`; the `ael` code does not change. Version 1.3.4 (28 October) answers three reports by Eduardo Piñas: a new
default WOW layer, WOW bilateral rebuilt with guided range weights, ACHF layers with a level and a spread per ring, an
optional fine-detail gate and a mirror scan. Version 1.3.5 (same day) makes the edge-aware WOW the default WOW layer, by
decision of the author, and names the layers of the Photoshop files by filter family. Version 1.3.6 (29 October) corrects two
problems that Francisco Bitto found in the soft logarithm and in the MGN. Version 1.4.0 (30 October) adds two experimental
connectors, for PixInsight and Photoshop (`plugins/pixinsight-ael/`, `plugins/photoshop-ael/`); the `ael` code does not
change. Version 1.4.1 (31 October) cures in the stack and in the NRGF three artefacts of a cloudy run of 2024, adds five
structure filter layers outside the defaults, and updates the dialogs of both connectors. Version 1.4.2 (2 November) adds
three filter layers outside the defaults (NAFE, the SWAP filter and the Larson–Sekanina gradient) and removes from
`3-RECERCA/tools/` twelve copies of third-party GPLv3 code, a script that called it and a C++ translation of it. Version
1.6.0 (12 December) adds base coverage, frame matching, seam tests, updated RAW connectors and two guides on inner-corona
artefacts. Version 1.6.1 (same day) steadies the weights at partially sampled sensor edges. Version 1.7.0 (25 December) adds
`ael.colour`, the skill `corona-colour`, the guide `docs/COLOUR.md` with four figures, and a form to share colour
measurements. The research notes behind it are not published; the guide and its validation record say what was done. One
large view of the author's finished image enters the repository, by the author's decision (below); until now only the plugin
icons showed it.

Version 1.5.0 (17 November) gives the filter layers an inner limit (one map of the lunar limb, the chromosphere,
prominences and beads, measured on the image), operators that lean less on the edges of the data, the FNRGF layer
and four gates; `ael/`, the documentation, the skills, the plugins and two build scripts of `tools/` change, and no
research note or tool is added.

| Included | Files | Notes |
|---|---:|---|
| `skills/` — eight Agent Skills | 40 | Snapshot of the working skills on 30 Sep 2026 (`eclipse-first-steps` revised and `coronagraph-comparison` added on 13 Oct), with their reference files and helper scripts; `corona-visualizations` (English) is new in 1.1.0, `eclipse-first-steps` (English) in 1.1.1, `coronagraph-comparison` (English) in 1.3.0; `eclipse-astrophotography` (English), contributed by Raúl Hussein, in 1.3.3; `corona-colour` (English) in 1.7.0 |
| `3-RECERCA/` — research notes | 202 | 180 numbered notes plus indexes, sources, prompts and reports of consultations with other models, small data tables |
| `3-RECERCA/tools/` — processing code | 4,339 | Python, shell and Photoshop JSX scripts, and the small JSON/CSV parameter files they read |
| `ael/`, `tests/`, `examples/`, `pyproject.toml`, `README_AEL.md` — the runnable package | 50 | Stacking, extinction, filter layers, structure images, unrolled views, coronal motion, coronagraph checks, layered Photoshop files and maps of hot and cool iron from anyone's data; 204 tests with known truth (1.7.0) |
| `docs/images/` | 5 | `V181_ferro_calent.jpg`: a reduced view (2400 × 1519 px) of the author's 2026 picture with the map of hot iron painted over it, © Pere Guerra Serra, outside the MIT licence. `colour_2017.jpg`: maps made from the photographs of Eclipse Megamovie 2017 volunteers (CC0 1.0) and SDO/AIA. `colour_2024.jpg` and `colour_more_cameras.jpg`: the same with nine volunteers of Eclipse Megamovie 2024, SDO/AIA and GOES/SUVI, under CC BY-SA 4.0 |
| `docs/` | 31 | Recipes, field lessons, validation records, two community case studies, the plugin guide, privacy and terms, and the paper's layers against the library (English); lessons for model developers (English); record of the author's contributions (Catalan) |
| `AGENTS.md`, `README.md`, `LICENSE` (MIT), `CITATION.cff`, `.claude-plugin/` | — | Entry points, licence, citation and plugin manifest |

| Left out | Why |
|---|---|
| RAW frames, calibration frames, Photoshop files, the final image and its views (except `docs/images/V181_ferro_calent.jpg` and the plugin icons, `icon.png`) | The author's photographs; published separately, with their own copyright |
| Data arrays (`.npy`, `.npz`), run logs, images and compiled libraries from `tools/` (about 1,500 files) | Data, not method; too large, and some are views of the image |
| The papers consulted (PDFs) | Copyright of their publishers; listed in `3-RECERCA/PAPERS_CONSULTED.md`, linked in `3-RECERCA/FONTS.md` |
| Final images of the same eclipse by other photographers, notes 177 and 181–184 (they start from or build on those images and presentations), and the research folders built on them (`moviment_estrobo_desplegada_20261002`, `capa_alineada_20261006`, `cronologia_vixen_20261007`) | Their copyright; used privately as an external judge only |
| Photographs of the Eclipse Megamovie volunteers, and the third camera of 2026 | Not ours; the guide says where the volunteers' photographs are |
| Data downloaded from K-Cor, SOHO/LASCO, SDO/AIA, GOES/SUVI, PROBA-2/SWAP and Proba-3/ASPIICS | Public, and not redistributed here; the skill `coronagraph-comparison` says where to get them and how to cite K-Cor |
| Note 81A, a transcription of a video tutorial | Not ours to publish |
| Raw answers from other AI models | Kept out for simplicity; prompts and reports are included |
| The reviewer's letter and synthetic test scripts (October 2026) | Private correspondence; the changes they led to are in the changelog |
| Third-party code copied during research (`umbra`, `eclipsetools`, `sunkit-image`, and since 1.4.2 Eric Buchlin's NAFE from `aia-movie`) | Not ours; available from their authors under their own licences (`aia-movie` is GPLv3; see `3-RECERCA/tools/v31_purs/LLEGEIX-ME_NAFE.md`) |

**Cleaning applied to every published text file:** absolute personal paths rewritten to `/Users/USUARI/…`;
e-mail addresses replaced by `[adreça]`; camera and lens serial numbers replaced by `[SÈRIE]`; one travel detail
removed. A scan for keys, tokens and passwords found none. No other content was edited: the notes and code are
as they were written. Since 1.3.0 one exception is recorded: in three passages of note 180, one of note 185 and
a few lines of the code behind them, the names of private persons, the words of a private message and a private
link were removed, and note 185 gained one closing line about this release. Each edit in a note is marked in its
text; the author's build log (not published) lists every replacement.
