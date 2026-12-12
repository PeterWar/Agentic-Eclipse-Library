"""Small shared-engine checks. Pass the plugin root, including for built ZIPs."""
from pathlib import Path
import sys
import tempfile

import numpy as np


def main():
    root = Path(sys.argv[1]).resolve()
    sys.path[:0] = [str(root/"python"), str(root/"runtime" if (root/"runtime").is_dir() else root.parents[1])]
    from datetime import datetime, timedelta
    from ael_auto import unique_files, decide
    from ael_workflow import automatic_stack, shared_radius, stack_review
    with tempfile.TemporaryDirectory() as d:
        files = [Path(d).resolve()/name for name in ("b.CR3", "a.CR3")]
        for f in files:
            f.touch()
        assert unique_files(files+files) == unique_files(files[::-1]) == sorted(files)
    # The shortest frame has a measured limb and too little light to register on
    # the corona. It is usable only if the other frames establish a physical track.
    for rate, expected in ((.1, 4), (2., 3)):
        lights = [dict(name=str(i), time=datetime(2026, 8, 12) + timedelta(seconds=i),
                       moon_full=dict(xy=[1500.+i*rate,1000.],r=450.,rms=.2),
                       exposure_s=.001 if i==0 else .025,
                       corona=dict(gates="passed" if i else "too faint"),
                       corona_full=[0.,0.] if i else None) for i in range(4)]
        run = decide(dict(lights=lights,reference=lights[1],centre_full=lights[1]["moon_full"]["xy"],
                          shape=[2000,3000],excluded=[]))
        assert len(run["used"]) == expected
        if expected == 4:
            assert run["used"][0]["placed"] == "measured lunar limb and checked lunar motion"
        else:
            assert all(row["file"] != "0" for row in run["used"])
    frames = [dict(exposure_s=e, path=str(i), moon_radius_px=r, reference_to_input=[[s,0,0],[0,s,0]])
              for i,(r,s,e) in enumerate(((450,1.,.001),(459,1.02,.001),(438,1.,2.),(None,1.,3.)))]
    fit = shared_radius(frames)
    assert fit["measured_on"] == ["0","1"]
    assert np.allclose([f["moon_radius_px"] for f in frames], [450,459,450,450])
    assert not automatic_stack(1)["match_frames"]
    settings = automatic_stack(4)
    assert (settings["entry"],settings["handover"],settings["edges"]) == ("share","gradual","common")
    assert settings["match_frames"] and settings["empty_pixels"] == "keep"
    seams = dict(verdict="WARN", lines_found=2, worst=[])
    params = dict(frames=frames, seams=seams, base_instant=dict(empty_pixels_left=43), entry={})
    rec = dict(parameters=params, gates=dict(one_moon_radius=True))
    for value,stop in (("PASS",False),("WARN",False),("FAIL",True),("NOT JUDGED",True)):
        seams["corona"] = dict(verdict=value)
        review=stack_review(rec)
        assert review["stop"] is stop and "43" in review["message"]
    peak = dict(level="FAIL", probe="time", outside_limb_px=4.5, around_moon_deg=92.5)
    seams["corona"] = dict(verdict="FAIL", lines_found=8, worst=[peak] + [dict(level="WARN")]*7)
    report = stack_review(rec)
    assert report["stop"] and "1 FAIL, 7 WARN" in report["message"]
    assert "time" in report["message"] and "4.5 px" in report["message"] and "92.5 degrees" in report["message"]
    peak["at_xy"] = [798, 33]
    params["canvas_shape"] = [600, 800]
    report = stack_review(rec)
    assert report["stop"] and "(798, 33)" in report["message"]
    assert "800 x 600" in report["message"] and "nearest image edge 1 px" in report["message"]
    seams["corona"]["lines_found"] = 25
    report = stack_review(rec)
    assert report["stop"] and "1 FAIL, 7 WARN" not in report["message"]
    del seams["corona"]
    assert stack_review(rec)["stop"]
    seams["corona"] = dict(verdict="PASS")
    seams["worst"] = [dict(level="FAIL", probe="exposures 1 to 2 s", outside_limb_px=4.5)]
    assert stack_review(rec)["stop"]
    params["frames"] = frames[:1]
    params["seams"] = dict(verdict="NOT JUDGED", lines_found=0)
    assert not stack_review(rec)["stop"] and "One photo" in stack_review(rec)["message"]
    print("PASS", root.name, "order, motion fallback, shared radius, coverage and automatic seam decisions")


if __name__ == "__main__":
    main()
