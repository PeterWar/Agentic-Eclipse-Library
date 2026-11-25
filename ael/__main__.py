"""Command line: ``python -m ael <command> ...`` (run ``python -m ael -h``)."""
import argparse
import json
import sys

import numpy as np

from . import CREDIT, __version__
from .geometry import EclipseGeometry


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ael", description=f"Agentic Eclipse Library {__version__}. {CREDIT}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for command, help_text in (("stack", "RAW/Bayer/linear RGB + frozen registration -> linear HDR stack"),
                               ("extinction", "linear stack + declared sky, air mass and k -> stack corrected "
                                              "for differential atmospheric extinction"),
                               ("filters", "linear stack -> corona filter layers and optional 16-bit PSB"),
                               ("coronagraph", "image + coronagraph/solar images, each in its own solar frame -> "
                                               "angular-structure correlations with their null and check sheets")):
        parser = sub.add_parser(command, help=help_text)
        parser.add_argument("--config", required=True, help="JSON recipe; paths relative to this file")
        parser.add_argument("--out", required=True, help="new output directory (must not exist)")
    cv = sub.add_parser("coverage", help="stack recipe -> what every base instant (the Moon the picture shows) leaves "
                                         "without clean data beside the limb; run it before stacking and ask the user")
    cv.add_argument("--config", required=True, help="the stack recipe (JSON)")
    cv.add_argument("--out", help="optional JSON file for the report (must not exist)")
    g = sub.add_parser("geometry", help="eclipse image -> geometry JSON measured on the image (the lunar disc, "
                                        "or the region without data around it)")
    g.add_argument("--input", required=True, help=".npy/.fits/.tif image, (H,W), (H,W,3) or (H,W,4) with alpha")
    g.add_argument("--valid", help="optional boolean mask (.npy) of observed pixels")
    g.add_argument("--out", required=True, help="geometry JSON to write (must not exist)")
    s = sub.add_parser("structure", help="linear composite -> structure images (mono, cool, measured colour)")
    s.add_argument("--input", required=True, help=".npy/.fits/.tif linear composite, (H,W) or (H,W,3)")
    s.add_argument("--geometry", required=True, help="geometry JSON (see ael.geometry.EclipseGeometry), or 'auto' "
                                                    "to measure it on the input")
    s.add_argument("--valid", help="optional boolean mask (.npy) of observed pixels")
    s.add_argument("--out", required=True)
    s.add_argument("--name", default="structure")
    p = sub.add_parser("polar", help="image in [0,1] (.npy/.tif/.png) -> unrolled views around Sun and Moon")
    p.add_argument("--input", required=True)
    p.add_argument("--geometry", required=True, help="geometry JSON, or 'auto' to measure it on the input")
    p.add_argument("--out", required=True)
    p.add_argument("--rmax", type=float, default=4.0)
    m = sub.add_parser("motion", help="RAW frames + JSON config -> motion analysis and animation")
    m.add_argument("--config", required=True)
    m.add_argument("--out", required=True)
    d = sub.add_parser("demo-motion", help="synthetic demonstration with known truth")
    d.add_argument("--out", required=True)
    t = sub.add_parser("selftest", help="run the tests with known truth")
    a = ap.parse_args(argv)

    from . import io as aio, pipelines
    if a.cmd in ("stack", "extinction", "filters", "coronagraph"):
        from .stack import stack_from_config
        from .develop import filters_from_config
        from .extinction import extinction_from_config
        from .coronagraph import structure_from_config
        run = dict(stack=stack_from_config, extinction=extinction_from_config, filters=filters_from_config,
                   coronagraph=structure_from_config)[a.cmd]
        try:
            print(json.dumps(run(a.config, a.out), indent=1))
        except (ValueError, FileExistsError, KeyError) as exc:
            ap.error(str(exc))
    elif a.cmd == "coverage":
        from pathlib import Path
        from .stack import coverage_from_config
        if a.out and Path(a.out).exists():
            ap.error(f"{a.out} already exists")
        try:
            report = coverage_from_config(a.config)
        except (ValueError, KeyError) as exc:
            ap.error(str(exc))
        text = json.dumps(report, indent=1)
        if a.out:
            Path(a.out).write_text(text + "\n")
        print(text)
    elif a.cmd == "geometry":
        from pathlib import Path
        from .geometry import measure_geometry
        if Path(a.out).exists():
            ap.error(f"{a.out} already exists")
        valid = np.load(a.valid).astype(bool) if a.valid else None
        try:
            geo, report = measure_geometry(aio.load_array(a.input), valid)
        except RuntimeError as exc:
            ap.error(str(exc))
        geo.to_json(a.out)
        print(json.dumps(dict(geometry=json.loads(geo.to_json()), report=report, file=a.out), indent=1, default=float))
    elif a.cmd == "structure":
        data = aio.load_array(a.input)
        valid = np.load(a.valid).astype(bool) if a.valid else None
        if a.geometry == "auto":
            from .geometry import measure_geometry
            geo = measure_geometry(data, valid)[0]
        else:
            geo = EclipseGeometry.from_json(a.geometry)
        r = pipelines.structure_from_linear(np.asarray(data, np.float32), geo, a.out, valid=valid, name=a.name)
        print(json.dumps(dict(files=r["files"], receipt=r["receipt"], gate=r["gate"]), indent=1))
    elif a.cmd == "polar":
        img = aio.load_array(a.input).astype(np.float32)
        if img.max() > 1.0:
            img = img / (65535.0 if img.max() > 255 else 255.0)
        if a.geometry == "auto":
            from .geometry import measure_geometry
            geo = measure_geometry(img)[0]
        else:
            geo = EclipseGeometry.from_json(a.geometry)
        r = pipelines.polar_views(img, geo, a.out, r_max_rsun=a.rmax)
        print(json.dumps(r, indent=1))
    elif a.cmd == "motion":
        try:
            r = pipelines.motion_from_config(a.config, a.out)
        except (ValueError, FileExistsError, KeyError) as exc:
            ap.error(str(exc))
        print(json.dumps({k: r[k] for k in ("classes", "confirmation", "detection_limit_km_s")}, indent=1, default=float))
        print(f"{len(r['candidates'])} candidates: check them by eye in candidates_visual_check.png")
    elif a.cmd == "demo-motion":
        print(json.dumps(pipelines.demo_motion_synthetic(a.out), indent=1, default=float))
    elif a.cmd == "selftest":
        from ._tests.runner import run
        return run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
