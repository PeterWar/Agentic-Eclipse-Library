"""Known-truth tests of the colour maps. A synthetic corona carries hot and cold iron in known places, far below its
brightness; the cameras displace, scale and distort their channels. Everything here is made up: no photograph is used."""
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy import ndimage as nd

from ael import colour as c
from ael.coronagraph import SolarFrame
from ael.geometry import EclipseGeometry

NR = c.RADII.size


def _raises(error, fn, *a, **k):
    try:
        fn(*a, **k)
    except error as e:
        return str(e)
    raise AssertionError(f"expected {error.__name__}")


def _field(seed, angle=6.0, radius=40.0):
    """A smooth random field of unit spread around the Sun: structure of a few degrees, long along the radius."""
    rng = np.random.default_rng(seed)
    f = sum(nd.gaussian_filter(rng.standard_normal((c.N_PA, NR)), (a, radius), mode=("wrap", "nearest")) /
            nd.gaussian_filter(rng.standard_normal((c.N_PA, NR)), (a, radius), mode=("wrap", "nearest")).std() * w
            for a, w in ((angle, 1.0), (4 * angle, 2.0)))
    return f / f.std()


BRIGHT, HOT, COLD = _field(1), _field(2), _field(3)


def _camera(seed, iron=1.2e-3, noise=6e-4, shift=(6e-4, -4e-4)):
    """Light of one camera: the same corona, its own tone in each channel, displaced channels, noise, and iron."""
    rng = np.random.default_rng(100 + seed)
    r = c.RADII[None]
    l = -5.5 * np.log(r) + .25 * BRIGHT * (r - .9)
    D = c._displacements(l)
    out = []
    for q, (tone, s, fe) in enumerate(((1.02 + .02 * seed, 1.0, COLD), (1.0, 0.0, HOT), (.98, -1.0, 0 * HOT))):
        f = tone * l + .01 * q * (l - l.mean(0)) ** 2 + s * (shift[0] * D[0] + shift[1] * D[1]) + iron * fe
        n = nd.gaussian_filter(rng.standard_normal(l.shape), (3, 2))
        out.append(np.exp(f + noise * n / n.std()))
    return np.stack(out).astype(np.float32)


def _satellite(pattern, seed=9):
    n = nd.gaussian_filter(np.random.default_rng(seed).standard_normal(pattern.shape), (3, 2))
    return np.exp(.8 * pattern + .4 * BRIGHT + .2 * n / n.std() - 3 * np.log(c.RADII)[None]).astype(np.float32)


def test_colour_finds_the_iron_where_it_was_put_and_nothing_else():
    lights = {f"camera {i}": _camera(i) for i in range(4)}
    zone = c.ZONES[1]
    maps = {n: c.colour_map(v, hydrogen=np.zeros((c.N_PA, NR), bool), zone=zone) for n, v in lights.items()}
    total = c.combine(maps.values())
    halves = [c.combine(list(maps.values())[k::2]) for k in (0, 1)]
    for line, truth, wrong in (("hot", HOT, COLD), ("cold", COLD, HOT)):
        good = c.compare(total, c.satellite_map(_satellite(truth), total), line)
        assert good["sigma"] > 5 and abs(good["peak_deg"]) <= .5 and good["correlation"] > good["chance"], (line, good)
        assert abs(c.compare(total, c.satellite_map(_satellite(_field(50)), total), line)["sigma"]) < 3.5
        assert c.compare(halves[0], halves[1], line)["sigma"] > 5
        crossed = c.compare(total, c.satellite_map(_satellite(wrong), total), line)
        assert crossed["correlation"] < .5 * good["correlation"], (line, crossed)
    # the red without the green anywhere: it follows the cold iron, and not the hot one
    red = c.combine([c.red_alone(v, hydrogen=np.zeros((c.N_PA, NR), bool), zone=zone) for v in lights.values()])
    own = c.compare(red, c.satellite_map(_satellite(COLD), red), "cold")
    assert own["sigma"] > 5 and abs(own["peak_deg"]) <= .5, own
    assert abs(c.compare(red, c.satellite_map(_satellite(HOT), red), "cold")["correlation"]) < .5 * own["correlation"]
    # a camera without iron gives nothing
    empty = c.combine([c.colour_map(_camera(i, iron=0.0), zone=zone) for i in range(4)])
    q = c.compare(empty, c.satellite_map(_satellite(HOT), empty), "hot")
    assert q["sigma"] < 3.5 and c.judge(satellite=q, cameras=q, other=q, false=0.0)[0] == "NOT SEEN"


def test_colour_hot_iron_alone_does_not_pass_for_cold_iron():
    lights = [_camera(i) for i in range(4)]
    for v in lights:                                               # the red channel loses its iron: only the green has some
        v[0] *= np.exp(-1.2e-3 * COLD).astype(np.float32)
    red = c.combine([c.red_alone(v, zone=c.ZONES[1]) for v in lights])
    assert abs(c.compare(red, c.satellite_map(_satellite(COLD), red), "cold")["sigma"]) < 3
    assert abs(c.compare(red, c.satellite_map(_satellite(HOT), red), "cold")["sigma"]) < 3


def test_colour_combine_in_any_order_and_with_rings_missing():
    maps = [c.colour_map(_camera(i), zone=c.ZONES[0]) for i in range(4)]
    a, b = c.combine(maps), c.combine(maps[::-1])
    assert np.array_equal(a.ok, b.ok)
    for line in ("hot", "cold"):
        x, y = getattr(a, line), getattr(b, line)
        assert np.allclose(x[a.ok], y[a.ok], atol=1e-9)
    cut = _camera(3)
    cut[:, :, c.RADII < 1.12] = np.nan                             # a wide Moon: no inner rings in this camera
    d = c.combine(maps[:3] + [c.colour_map(cut, zone=c.ZONES[0])])
    assert d.ok.any(0).all() and np.isfinite(d.hot[d.ok]).all() and d.ok.mean() > .99 * a.ok.mean()
    assert "no maps" in _raises(ValueError, c.combine, [])


def test_colour_the_null_has_every_rotation_of_ten_degrees_or_more():
    m = c.colour_map(_camera(0), zone=c.ZONES[1])
    o = c._rotations(m.hot, m, c.satellite_map(_satellite(HOT), m))
    null = np.r_[o[0][40:-39], o[1]]
    assert null.size == 2801
    turns = (np.arange(c.N_PA)[40:-39] * .25 + 180) % 360 - 180
    assert abs(turns).min() == 10 and (turns == 10).any() and (turns == -10).any()


def test_colour_false_colours_stay_far_below_the_real_ones():
    lights = {n: _camera(n) for n in range(4)}
    h = np.zeros((c.N_PA, NR), bool)
    maps = {n: c.colour_map(v, hydrogen=h) for n, v in lights.items()}
    total = c.combine(maps.values())
    sat = {"hot": c.satellite_map(_satellite(HOT), total)}
    real = c.compare(total, sat["hot"], "hot")["correlation"]
    fake = c.false_colours(lights, maps, hydrogen=h, satellites=sat, draws=3)
    assert real > 2 * fake["hot"]["satellite"], (real, fake)
    assert fake["cold"]["satellite"] == 0.0 and fake["draws"] == 3          # no satellite given for the cold line


def _image(light, frame, shape):
    r, pa = frame.solar_maps(shape)
    at = [pa / .25, (r - c.RADII[0]) / .004]
    v = np.stack([nd.map_coordinates(np.concatenate([np.log(p), np.log(p[:1])]), at, order=1, mode="nearest")
                  for p in light], -1)
    return np.where((r > 1.0)[..., None], np.exp(v), np.nan).astype(np.float32)


def _frame(shape=(820, 860), rsun=170.0, north=20.0, mirrored=False):
    geo = EclipseGeometry(shape=shape, sun_xy=(431.3, 409.6), sun_radius_px=rsun, north_deg=north, mirrored=mirrored)
    return geo, SolarFrame.from_geometry(geo, 15.0)


def test_colour_displacement_of_the_channels_in_pixels():
    geo, frame = _frame()
    still = _camera(0, iron=0, noise=0, shift=(0, 0))
    still[0], still[2] = still[1], still[1]
    im = _image(still, frame, geo.shape)
    y, x = np.mgrid[:geo.shape[0], :geo.shape[1]].astype(float)
    r, pa = frame.to_solar(x - .30, y + .20)                    # the red image lies 0.30 px right and 0.20 px up
    im[..., 0] = np.where(np.isfinite(im[..., 1]), np.exp(nd.map_coordinates(
        np.concatenate([np.log(still[1]), np.log(still[1][:1])]), [pa / .25, (r - c.RADII[0]) / .004], order=1,
        mode="nearest")), np.nan)
    d = c.channel_shift(im, frame)
    assert np.allclose(d["R"], (.30, -.20), atol=.03), d
    assert np.allclose(d["B"], (0, 0), atol=.02), d


def test_colour_white_light_catches_a_wrong_north_and_a_mirror():
    good = {i: _camera(i) for i in range(3)}
    turned = np.roll(_camera(3), 24, axis=1)                     # +6 degrees of position angle
    mirrored = np.roll(_camera(4)[:, ::-1], 1, axis=1)
    w = c.white_light(dict(good, turned=turned, mirrored=mirrored))
    assert all(w[i]["valid"] and w[i]["best_rotation_deg"] == 0 and not w[i]["mirrored"] for i in good)
    assert not w["turned"]["valid"] and w["turned"]["best_rotation_deg"] == 6.0 and not w["turned"]["mirrored"]
    assert not w["mirrored"]["valid"] and w["mirrored"]["mirrored"]
    assert c.white_light({"alone": good[0]})["alone"]["valid"] is None
    # one wrong camera among three does not throw out the two good ones, nor correct their north
    w = c.white_light({0: good[0], "turned": turned, 1: good[1]})
    assert w[0]["valid"] and w[1]["valid"] and w[0]["best_rotation_deg"] == w[1]["best_rotation_deg"] == 0
    assert not w["turned"]["valid"] and w["turned"]["best_rotation_deg"] == 6.0
    # a camera without data on the ring is not a reference, and gets no advice
    empty = good[1].copy()
    empty[:, :, c.RADII < 1.3] = np.nan
    w = c.white_light({0: good[0], "empty": empty})
    assert w[0]["valid"] is None and not w["empty"]["valid"] and w["empty"]["best_rotation_deg"] is None


def test_colour_inject_comes_back_where_it_was_put():
    geo, frame = _frame()
    im = _image(_camera(0, iron=0.0, noise=2e-4), frame, geo.shape)
    pattern = np.roll(HOT, 300, axis=0)
    m = c.colour_map(c.unroll_light(c.inject(im, frame, pattern, .1), frame), zone=c.ZONES[1])
    back = c.compare(m, c._band(HOT, *m.band)[:, c._zone(m.zone)], "hot")
    assert back["peak_deg"] == 75.0, back
    assert "whole grid" in _raises(ValueError, c.inject, im, frame, pattern[:, :50], .1)
    keep = c.unroll_light(im, frame)
    a, b = c.unroll_light(c.inject(im, frame, pattern, .1), frame), keep
    assert np.array_equal(a[0], b[0], equal_nan=True) and np.array_equal(a[2], b[2], equal_nan=True)


def test_colour_unroll_says_where_there_is_no_data():
    geo, frame = _frame()
    im = _image(_camera(0), frame, geo.shape)
    hole = np.zeros(geo.shape, bool)
    hole[:, 640:] = True
    light = c.unroll_light(im, frame, valid=~hole)
    r, pa = np.meshgrid(c.RADII, c.PA)
    x, _ = frame.to_pixels(r, pa)
    assert not np.isfinite(light[:, x > 640]).any() and np.isfinite(light[:, (x < 620) & (r > 1.1) & (r < 2.1)]).all()
    whole = c.unroll_light(im, frame)
    k = np.isfinite(light) & (x < 620)
    assert np.allclose(light[k], whole[k], rtol=1e-5)
    _raises(ValueError, c.unroll_light, im[..., 0], frame)


def test_colour_measurement_carries_only_what_was_written():
    light = _camera(0)
    with tempfile.TemporaryDirectory() as td:
        f = c.save_measurement(Path(td) / "a.npz", light, dict(eclipse="2027-08-02", camera="X", frames=40))
        back, meta = c.load_measurement(f)
        k = c.RADII <= 2.2
        assert np.array_equal(back[..., k], light[..., k]) and np.isnan(back[..., ~k]).all()
        assert set(meta) == {"format", "library", "pa_step_deg", "pa_zero", "smooth_rsun", "about"}
        assert meta["about"] == dict(eclipse="2027-08-02", camera="X", frames=40)
        assert "unknown keys" in _raises(ValueError, c.save_measurement, Path(td) / "b.npz", light, dict(gps="41N"))
        _raises(FileExistsError, c.save_measurement, f, light)
        np.savez(Path(td) / "c.npz", other=light)
        _raises(ValueError, c.load_measurement, Path(td) / "c.npz")
        assert c.save_measurement(Path(td) / "d", light) == Path(td) / "d.npz"               # the name that is really written
        _raises(FileExistsError, c.save_measurement, Path(td) / "d", light)
        whole = f.read_bytes()
        (Path(td) / "cut.npz").write_bytes(whole[:len(whole) // 2])
        (Path(td) / "page.npz").write_text("<html>not here</html>")
        np.save(Path(td) / "array.npy", light)
        with np.load(f) as z:
            np.savez(Path(td) / "list.npz", **dict({k: z[k] for k in z.files}, meta=json.dumps(dict(format="ael-colour-1", about=["me"]))))
        for bad in ("cut.npz", "page.npz", "array.npy", "list.npz"):
            assert "not a colour measurement" in _raises(ValueError, c.load_measurement, Path(td) / bad), bad
        np.savez_compressed(Path(td) / "huge.npz", light=np.zeros((3, 1440, 5000)), radii_rsun=c.RADII, meta="{}")
        assert "far larger" in _raises(ValueError, c.load_measurement, Path(td) / "huge.npz")


def test_colour_paint_touches_only_the_ring_where_both_halves_agree():
    geo, frame = _frame()
    maps = [c.colour_map(_camera(i), zone=c.ZONES[1], band=c.VIEW_BAND) for i in range(2)]
    total, both = c.view(maps, "hot")
    pic = np.full(geo.shape + (3,), .4, np.float32)
    out = c.paint(pic, frame, total, both)
    r, pa = frame.solar_maps(geo.shape)
    changed = np.abs(out - pic).max(2) > 0
    assert changed.any() and not changed[(r < 1.26) | (r > 1.61)].any()
    z, seen = c._on_plane(np.where(both > .2, total, 0), r, pa)
    assert not changed[~seen].any() and not changed[seen & (z < .75)].any()
    s = c.sheet([("a", total, (1, .6, .2)), ("b", both, (1, 1, 1))], size=300)
    assert s.shape == (340, 600, 3) and s.dtype == np.uint8


def test_colour_solar_p_angle():
    for t, p in (("2026-08-12T18:29", 15.19), ("2024-04-08T18:15", -26.23), ("2017-08-21T17:20", 18.20)):
        assert abs(c.solar_p_angle_deg(t) - p) < .03


def test_colour_verdicts():
    good = dict(sigma=9.0, correlation=.5, chance=.2, peak_deg=0.0)
    weak = dict(sigma=3.7, correlation=.12, chance=.12, peak_deg=0.0)
    none = dict(sigma=.5, correlation=.02, chance=.2, peak_deg=80.0)
    full = dict(satellite=good, other=none, cameras=good, halves=[good, good], false=.05)
    assert c.judge(**full) == ("PASS", [])
    assert c.judge(**dict(full, cameras=weak))[0] == "CANDIDATE"
    assert c.judge(**dict(full, halves=[good, none]))[0] == "CANDIDATE"
    assert c.judge(**dict(full, cameras=None, halves=None))[0] == "CANDIDATE"
    assert c.judge(**dict(full, other=None))[0] == "CANDIDATE"
    assert c.judge(**dict(full, false=None))[0] == "CANDIDATE"
    assert c.judge(**dict(full, satellite=None, other=None, halves=None))[0] == "CANDIDATE"
    assert c.judge(**dict(full, satellite=weak))[0] == "NOT SEEN"
    assert c.judge(**dict(full, satellite=dict(good, peak_deg=2.0)))[0] == "NOT SEEN"
    assert c.judge(**dict(full, other=good))[0] == "NOT SEEN"
    assert c.judge(**dict(full, false=.3))[0] == "NOT SEEN"
    assert c.judge(cameras=weak)[0] == "NOT SEEN"
    blank = dict(none, sigma=float("nan"))                                    # a blank image is not a control passed
    assert c.judge(**dict(full, other=blank))[0] == "CANDIDATE"
    assert c.judge(**dict(full, halves=None))[0] == "CANDIDATE" and c.judge(**dict(full, halves=[good, blank]))[0] == "CANDIDATE"
    assert c.judge(**full, alone=good) == ("PASS", []) and c.judge(**full, alone=none)[0] == "CANDIDATE"
    assert c.judge()[0] == "NOT JUDGED"


def _fits(path, pattern, corners=False, exposure=2.0):
    from astropy.io import fits
    n, scale, rsun = 700, 5.0, 950.0
    y, x = np.mgrid[:n, :n] - (n - 1) / 2.0
    r, pa = np.hypot(x, y) * scale / rsun, np.degrees(np.arctan2(-x, y)) % 360       # FITS: y up, east to the left
    v = nd.map_coordinates(np.concatenate([pattern, pattern[:1]]), [pa / .25, (r - c.RADII[0]) / .004], order=1, mode="nearest")
    v = v * exposure
    if corners:
        v = np.where(np.abs(x + y) > .95 * n * .70711, 0, v)
    h = fits.PrimaryHDU(v.astype(np.float32))
    h.header.update(CTYPE1="HPLN-TAN", CTYPE2="HPLT-TAN", CUNIT1="arcsec", CUNIT2="arcsec", CRPIX1=(n + 1) / 2,
                    CRPIX2=(n + 1) / 2, CDELT1=scale, CDELT2=scale, CRVAL1=0.0, CRVAL2=0.0, RSUN_OBS=rsun, EXPTIME=exposure)
    h.writeto(path)


def test_colour_satellite_reader():
    try:
        import astropy  # noqa: F401
    except ImportError:
        raise unittest.SkipTest("astropy is not installed")
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        sat = _satellite(HOT)
        _fits(t / "a.fits", sat)
        _fits(t / "short.fits", sat * 7, exposure=.005)           # left out: far shorter than the other
        a = c.read_satellite([t / "a.fits", t / "short.fits"])
        k = slice(20, 180)
        assert np.corrcoef(np.log(a[:, k]).ravel(), np.log(sat[:, k]).ravel())[0, 1] > .995
        assert abs(np.median(a[:, k] / sat[:, k]) - 1) < .02
        _fits(t / "cut.fits", sat, corners=True)
        b = c.read_satellite(t / "cut.fits")
        assert np.isnan(b).any() and np.isfinite(b[:, :60]).all() and np.nanmin(b) > 0


def test_colour_config_end_to_end():
    try:
        import astropy  # noqa: F401
    except ImportError:
        raise unittest.SkipTest("astropy is not installed")
    geo, frame = _frame()
    quiet = lambda *_: None
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        geo.to_json(t / "geometry.json")
        fr = dict(geometry="geometry.json", p_angle_deg=15.0)
        for i in range(3):
            np.save(t / f"cam{i}.npy", _image(_camera(i, iron=1.5e-3), frame, geo.shape))
        c.save_measurement(t / "friend.npz", _camera(3, iron=1.5e-3), dict(camera="a friend's"))
        _fits(t / "hot.fits", _satellite(HOT))
        _fits(t / "other.fits", _satellite(_field(50)))
        _fits(t / "blank.fits", np.zeros((c.N_PA, NR)))
        from PIL import Image
        Image.fromarray(np.full(geo.shape + (3,), 90, np.uint8)).save(t / "picture.png")
        cfg = dict(cameras=[dict(name=f"cam{i}", image=f"cam{i}.npy", frame=fr, about=dict(camera=f"model {i}"))
                            for i in range(2)] + [dict(name="friend", measurement="friend.npz")],
                   satellites=[dict(name="hot channel", line="hot", zone=[1.27, 1.6], images="hot.fits", other=["other.fits"])],
                   picture=dict(image="picture.png", frame=fr), false_draws=1, share=True)
        (t / "recipe.json").write_text(json.dumps(cfg), encoding="utf-8-sig")            # as some Windows editors save it
        r = c.colour_from_config(t / "recipe.json", t / "out", progress=quiet)
        hot = [x for x in r["results"] if x["line"] == "hot"]
        assert [x["verdict"] for x in hot] == ["PASS"], r
        full = json.loads((t / "out" / "colour.json").read_text())
        assert {x["verdict"] for x in full["results"] if x["line"] == "cold"} <= {"CANDIDATE", "NOT SEEN"}   # no satellite
        assert full["painted"] == [dict(line="hot", zone_rsun=[1.27, 1.6])]
        assert all(("red_without_the_green" in x) == (x["line"] == "cold" and x["satellite"] is not None) for x in full["results"])
        for f in ("maps.npz", "sheet_hot.png", "sheet_cold.png", "painted.jpg", "receipt.json", "measurements/cam0.npz"):
            assert (t / "out" / f).is_file(), f
        assert not (t / "out" / "measurements" / "friend.npz").exists()        # not ours to share again
        _raises(FileExistsError, c.colour_from_config, t / "recipe.json", t / "out", progress=quiet)
        for bad, why in ((dict(cfg, camera=[]), "unknown keys"), (dict(cfg, cameras=[]), "non-empty"),
                         (dict(cfg, satellites=[dict(cfg["satellites"][0], zone=[1.27, 2.15])]), "covers"),
                         (dict(cfg, cameras=[dict(name="x", image="cam0.npy")]), "frame"),
                         (dict(cfg, cameras=[dict(name="x", image="none.npy", frame=fr)]), "not found"),
                         (dict(cfg, cameras=[dict(name="x", image="picture.png", frame=fr)]), "finished picture"),
                         (dict(cfg, cameras=[dict(cfg["cameras"][0], name=n) for n in ("Canon", "canon")]), "repeated"),
                         (dict(cfg, cameras=[dict(cfg["cameras"][0], name=n) for n in ("a", "b")]), "same measurement"),
                         (dict(cfg, satellites=[dict(cfg["satellites"][0], other=["blank.fits"])]), "other: the satellite covers 0%"),
                         (dict(cfg, satellites=[dict(cfg["satellites"][0], images="geometry.json")]), "cannot be read"),
                         (dict(cfg, satellites=[dict(cfg["satellites"][0], zone=1.27)]), "zone is")):
            (t / "bad.json").write_text(json.dumps(bad))
            assert why in _raises(ValueError, c.colour_from_config, t / "bad.json", t / "bad", progress=quiet), why
            assert not (t / "bad").exists()
