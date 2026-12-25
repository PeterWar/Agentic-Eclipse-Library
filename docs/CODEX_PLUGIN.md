# AEL for Codex

Agentic Eclipse Library is available as a desktop plugin with eight guided workflows and the bundled
AEL 1.7.0 numerical engine. Plugin version 1.2.0 is independently versioned from the Python library.
The repository marketplace works independently of OpenAI's public directory review.

![AEL synthetic workflow demonstration](../plugins/codex-ael/assets/synthetic-workflow.png)

*Synthetic test data: a full linear input, a structure display and a polar view. This is a software
demonstration, not an astronomical observation. The logarithmic view of the linear input is for display.*

## Install

With a recent Codex CLI:

```
codex plugin marketplace add PeterWar/Agentic-Eclipse-Library
codex plugin add agentic-eclipse-library@pere-guerra-eclipse
```

In the desktop app, add the repository marketplace, open the Plugins Directory, select
**Pere Guerra · Eclipse** and install **Agentic Eclipse Library**. After installation, start a new local
chat so that the skills can be discovered. If an older client does not have `codex plugin add`, use
the desktop directory or update the client through its normal update flow.

The plugin requires local execution and Python 3.10+. It checks dependencies before processing.
Installing the plugin does not install Python packages silently. See the bundled
[setup instructions](../plugins/codex-ael/docs/USAGE.md). Photoshop is optional; it is needed only to
open/edit Photoshop deliverables, not for AEL's numerical processing.

## Ask in your language

- “Help me process these eclipse RAWs and preserve the originals.”
- “Inspect this ring and find where it first appears in the processing.”
- “Make a polar view with the solar geometry I measured.”
- “Is there hot or cool iron in the colour of my eclipse photos?”
- “Show me a clearly labelled synthetic demonstration.”

The eight workflows cover onboarding, calibration/stacking, filter layers, artefact diagnosis,
structure/polar/motion views, coronagraph comparisons, hot and cool iron in the colour of ordinary cameras and a whole case taken to an accepted editable master
(contributed by Raúl Hussein). An agent must measure inputs and explain
uncertainties; the plugin is not a one-click reconstruction of a finished photograph.

## Validation and limitations

The first ZIP was extracted into a separate directory and exercised using Python 3.12 on macOS.
All 84 bundled AEL tests passed with zero skips. Seventeen integration checks covered dependency
reporting without installed packages, missing-dependency messages, refusal to overwrite existing output,
the synthetic motion demonstration, full-canvas structure output, preservation of input hashes and
rejection of unsupported colour input and output-name path escapes.

The bundled runtime was checked byte for byte against the maintained AEL source. The six skills passed
structural validation and their entrypoint links resolved inside the package. Native Codex marketplace
installation was also tested. These checks do not prove usability on every platform or validate new
astronomical data. Windows and Linux have not been exercised for this plugin release.

Version 1.1.0 adds the seventh workflow, `eclipse-astrophotography`, contributed by Raúl Hussein, with his
three-camera case study and the corrected NRGF description in the field lessons. Its ZIP passed the same seventeen
integration checks, including the 84 bundled AEL tests, and the new skill's twelve packaging checks
(`tools/test_astro_skill_integration.py`). The numerical code is that of 1.3.2.

Version 1.1.1 bundles AEL 1.3.4, with the lessons from the reports of Eduardo Piñas: a new default WOW layer, WOW bilateral rebuilt
with guided range weights for data that reach the lunar limb, ACHF layers with a level and a spread per ring, the
optional fine-detail gate and the mirror scan. Its ZIP passed the seventeen integration checks, including the 107
bundled AEL tests.

Version 1.1.2 bundles AEL 1.3.5: the edge-aware WOW (called WOW bilateral in 1.3.4) is the default WOW layer, the
plain WOW is optional, and the layers of the Photoshop files are named by filter family (01 NRGF to 05 WOW). Its ZIP
passed the seventeen integration checks, including the 108 bundled AEL tests.

Version 1.1.3 bundles AEL 1.3.6: the soft logarithm of `ael.render` no longer returns −∞ for strongly negative
values, and the MGN no longer depends on the units of the input; Francisco Bitto found both. Its ZIP passed the
seventeen integration checks, including the 110 bundled AEL tests.

Version 1.1.4 bundles AEL 1.4.0. The engine's code is that of 1.3.6; the library version adds connectors for
PixInsight and Photoshop, which are not part of this plugin.

Version 1.1.5 bundles AEL 1.4.1. `ael.stack` can hand over gradually from one exposure to the next shorter one
(`handover: 'gradual'`), so that the grain does not jump where a longer exposure stops being used, and takes a map of
sensor defects whose pixels leave every frame (`defects`, and hot pixels found per exposure). The NRGF of the filter
bank no longer steps where the frame's edge or the Moon cuts its annuli (`partial_annuli='chain'` in
`ael.radial`). Five structure filter layers are new, outside the defaults: `hessian_ridge`, `steerable_g2`, `mmt`,
`noise_gate` and `coherence_diffusion` ([what they do and what two optics confirm](STRUCTURE_FILTERS.md)). The
connectors for PixInsight and Photoshop also changed; they are not part of this plugin. Its ZIP passed the seventeen
integration checks, including the 124 bundled AEL tests.

Version 1.1.6 bundles AEL 1.4.2. Three filter layers are new, outside the defaults: `nafe` (Druckmüller 2013),
`swap` (the SWAP filter of Seaton et al. 2023) and `larson_sekanina_1` and `larson_sekanina_0.4` (the rotational
gradient of Larson & Sekanina 1984; [what they do and how they were checked](NAFE_SWAP_LARSON_SEKANINA.md)).
Its ZIP passed the seventeen integration checks, including the 137 bundled AEL tests.

Version 1.1.7 bundles AEL 1.5.0. The filter layers keep off the lunar limb, the chromosphere, prominences and beads
(one map measured on the image, `ael.zones.inner_zones`); the MGN, the isotropic ACHF, the local RHEF and the Hessian
layer use operators that lean less on the edges of the data; `fnrgf` is a new layer outside the defaults; and
`filters` prints a verdict ([how to read it, and what was measured](INNER_LIMIT.md)). Its skill for filter layers reads
that verdict in three steps. Its ZIP passed the seventeen integration checks, including the 157 bundled AEL tests.

Version 1.2.0 bundles AEL 1.7.0 and adds the eighth workflow, `corona-colour`: hot and cool iron in the colour of ordinary
cameras, with the verdicts and limits of [the guide](COLOUR.md). Its ZIP passed the seventeen integration checks, including the
204 bundled AEL tests.

AEL 1.5.0 retains boundary bands in both WOW layers, some fine-detail sign inversion in the worst sectors of the
default edge-aware WOW, and rings of the plain WOW next to a lunar limb that the data reach. Of the layers of 1.4.2,
NAFE draws a light ring next to the lunar limb, and the Larson–Sekanina layers copy what is narrower than Δθ at ±Δθ. See [field lessons](FIELD_LESSONS.md). The plugin's structure launcher preserves the full
canvas and defaults to mono; the underlying historical CLI has different display defaults.

## Privacy, licence and support

The plugin has no MCP server, lifecycle hooks, telemetry, credential reader, paid-model client or uploader.
Numerical processing runs locally. Dependency installation may download from PyPI. Public reference data
is obtained only when needed and authorized. The AI host's policies still govern prompts and tool outputs
in the chat; local processing does not mean the entire chat is offline.

The historical research archive is kept in the repository, outside the plugin package. Source code and
plugin are MIT licensed. Credit is welcome, not a licence condition. Report reproducible problems through
[GitHub Issues](https://github.com/PeterWar/Agentic-Eclipse-Library/issues), without private photographs or
personal information unless you intentionally choose to publish them.

Read the [privacy policy](CODEX_PLUGIN_PRIVACY.md) and [licence and terms](CODEX_PLUGIN_TERMS.md).

## Maintainers

The plugin lives in `plugins/codex-ael/`. Its runtime and reference snapshots come from the maintained
root package. Use `tools/build_codex_plugin_20261016.py --sync --out NEW.zip` to refresh and package them,
then `tools/test_codex_plugin.py NEW.zip NEW_VALIDATION_DIR` with the supported Python environment.
The output ZIP is never overwritten. `BUNDLE_CONTENTS.json` records the file hashes and runtime source commit.
Update the snapshot and the package version deliberately when the maintained AEL engine changes.
