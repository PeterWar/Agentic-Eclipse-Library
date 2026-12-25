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
                                               "angular-structure correlations with their null and check sheets"),
                               ("colour", "linear RGB stacks (or measurements shared by others) + satellite images -> "
                                          "maps of the hot and the cold corona from the colour alone, with a verdict")):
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
    se = sub.add_parser("seams", help="image or filter layer + geometry -> lines parallel to the Moon's limb, all "
                                      "around. With --against, the change from another version is judged; alone, the "
                                      "lines are candidates (`ael stack` judges its own weights)")
    se.add_argument("--input", required=True, help=".npy/.tif/.png image or layer, (H,W) or (H,W,3)")
    se.add_argument("--against", help="the same image made by another recipe or in the previous version (same canvas): "
                                      "what both share cancels, and the change is judged (FAIL, WARN or PASS)")
    se.add_argument("--geometry", required=True, help="geometry JSON of that canvas, with the Moon the picture shows")
    se.add_argument("--valid", help="optional boolean .npy: where the image has data")
    se.add_argument("--protect", help="optional boolean .npy: what is not corona (limb, chromosphere, prominences, "
                                      "beads), left out like missing data")
    se.add_argument("--levels", action="store_true",
                    help="the input is a filter layer or a displayed image, not linear light: the thresholds must "
                         "come from --reference-arc (or --fail and --warn, across 1 px)")
    se.add_argument("--reference-arc", nargs=2, type=float, metavar=("FROM", "TO"),
                    help="an arc that you accept by eye, in degrees clockwise from the top of the image (read on "
                         "--against when there is one)")
    se.add_argument("--exclude-arc", nargs=2, type=float, action="append", default=[], metavar=("FROM", "TO"),
                    help="an arc to leave out, such as prominences (repeatable)")
    se.add_argument("--fail", type=float, help="fold across 1 px from which a line fails")
    se.add_argument("--warn", type=float, help="fold across 1 px from which a line is a warning")
    se.add_argument("--arc-deg", type=float, default=6.0,
                    help="degrees of limb over which the fold is averaged (6). A finer arc, such as 2, sees shorter "
                         "lines and reads more noise")
    se.add_argument("--min-arc-deg", type=float, default=4.0, help="shortest line that counts, in degrees (4)")
    se.add_argument("--from-px", type=float, default=3.0, help="first distance outside the limb that is judged (3)")
    se.add_argument("--reach-px", type=float, default=30.0, help="last distance outside the limb that is judged (30)")
    se.add_argument("--out", help="new directory for seams.json and limb_folds.png (must not exist)")
    t = sub.add_parser("selftest", help="run the tests with known truth")
    a = ap.parse_args(argv)

    from . import io as aio, pipelines
    if a.cmd in ("stack", "extinction", "filters", "coronagraph", "colour"):
        from .stack import stack_from_config
        from .develop import filters_from_config
        from .extinction import extinction_from_config
        from .colour import colour_from_config
        from .coronagraph import structure_from_config
        run = dict(stack=stack_from_config, extinction=extinction_from_config, filters=filters_from_config,
                   coronagraph=structure_from_config, colour=colour_from_config)[a.cmd]
        try:
            print(json.dumps(run(a.config, a.out), indent=1))
        except (ValueError, OSError, KeyError) as exc:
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
    elif a.cmd == "seams":
        from pathlib import Path
        from . import seams
        if a.out and Path(a.out).exists():
            ap.error(f"{a.out} already exists")
        geo = EclipseGeometry.from_json(a.geometry)
        if geo.moon_xy is None or geo.moon_radius_px is None:
            ap.error("the geometry has no Moon: measure it first (ael geometry)")
        image = np.asarray(aio.load_array(a.input), np.float32)
        other = np.asarray(aio.load_array(a.against), np.float32) if a.against else None
        valid = np.load(a.valid).astype(bool) if a.valid else None
        protect = np.load(a.protect).astype(bool) if a.protect else None
        try:
            r = seams.limb_folds(image, (*geo.moon_xy, geo.moon_radius_px), against=other, valid=valid,
                                 protect=protect, relative=not a.levels, reference_arc=a.reference_arc,
                                 exclude_arcs=a.exclude_arc, fail_at=a.fail, warn_at=a.warn, from_px=a.from_px,
                                 reach_px=a.reach_px, arc_deg=a.arc_deg, min_arc_deg=a.min_arc_deg)
        except ValueError as exc:
            ap.error(str(exc))
        maps, dist = r.pop("maps"), r.pop("distance_px")
        r.pop("angle_deg")
        r["input"] = str(a.input)
        r["against"] = str(a.against) if a.against else None
        if a.out:
            out = Path(a.out)
            out.mkdir(parents=True)
            import cv2
            judged = (dist >= a.from_px) & (dist <= a.reach_px)
            level = seams.FOLD_FAIL if not a.levels and a.fail is None else (a.fail or float(np.nanmax(np.abs(maps[1][judged])) or 1))
            picture = np.clip(np.nan_to_num(np.abs(maps[1][judged])) / level, 0, 1)
            cv2.imwrite(str(out / "limb_folds.png"), (np.repeat(picture, 4, axis=0) * 255 + .5).astype(np.uint8))
            (out / "seams.json").write_text(json.dumps(r, indent=1) + "\n")
            r["files"] = dict(report=str(out / "seams.json"), picture=str(out / "limb_folds.png"))
        print(json.dumps(r, indent=1))
        if r["verdict"] == "NOT JUDGED":
            print(f"seams: NOT JUDGED ({r['note']}). This is not a pass.", file=sys.stderr)
            return 2
        what = ("line(s) that the change introduced" if a.against else "line(s) along the limb")
        print(f"seams: {r['verdict']} · {r['lines_found']} {what}"
              + (f", {r['lines_removed']} removed" if a.against else "")
              + f" · {r['samples_judged']} samples judged ({100 * r['judged_fraction']:.1f} % of the surroundings of the "
                f"Moon)"
              + (f" · {r['samples_on_borrowed_threshold']} of them against the threshold of the nearest distance"
                 if r.get("samples_on_borrowed_threshold") else ""), file=sys.stderr)
        for w in r["worst"][:8]:
            print(f"  {w['level']} · {w['from_deg']:g} to {w['to_deg']:g} deg, {w['distance_px']:g} px outside the limb, "
                  f"across {w['step_px']} px: {w['fold']:g} (threshold {w['threshold']:g})"
                  + (" · the line changed sign" if w.get("sign_flip") else ""), file=sys.stderr)
        if r["verdict"] == "CANDIDATES":
            print("  These are candidates, not a verdict: " + r["note"], file=sys.stderr)
        return 1 if r["verdict"] == "FAIL" else 0
    elif a.cmd == "selftest":
        from ._tests.runner import run
        return run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
