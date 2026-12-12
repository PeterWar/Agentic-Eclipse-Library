"""Seams: the line a stack draws where it changes its frames all at once (docs/SEAMS.md)."""
import json
import tempfile
from pathlib import Path

import numpy as np

from .test_base_instant import _case
from .test_develop import raises


def _moons(n, shift, sun=(200.0, 200.0)):
    return [(sun[0] + shift * (.5 - k / (n - 1)), sun[1] + .3 * shift * (.5 - k / (n - 1))) for k in range(n)]


def _by_hand(ramp, *, n=24, shift=12.0, radius=120.0, shape=(400, 400), random=2):
    """A stack of ``n`` frames whose only weight is ``ramp(distance to the frame's own limb)``."""
    from ael import seams
    y, x = np.mgrid[:shape[0], :shape[1]].astype(np.float32)
    trace = seams.Provenance(shape, n, random=random)
    weights = []
    for k, c in enumerate(_moons(n, shift)):
        w = np.asarray(ramp(np.hypot(x - c[0], y - c[1]) - radius), np.float32)
        trace.add(k, w)
        weights.append(w)
    return trace, weights, (200.0, 200.0, radius)


def test_a_hard_cut_draws_a_seam_and_a_wide_ramp_does_not():
    from ael.stack import smoothstep
    hard, _, moon = _by_hand(lambda d: d > 6)
    wide, _, _ = _by_hand(lambda d: smoothstep(d, 2, 14))
    bad, good = hard.report(moon=moon), wide.report(moon=moon)
    assert bad['verdict'] == 'FAIL' and bad['passed'] is False and bad['lines_found'] > 0
    assert bad['largest_fold'] >= 0.003 and bad['worst'][0]['kind'] == 'fold' and bad['worst'][0]['step_px'] == 1
    # Each line is placed around the Moon, and none inside it nor within the first pixels beside missing data.
    assert all(r['outside_limb_px'] > 0 and 0 <= r['around_moon_deg'] < 360 for r in bad['worst'])
    assert good['verdict'] == 'PASS' and good['passed'] is True and good['lines_found'] == 0
    assert good['largest_fold'] < bad['largest_fold'] / 3
    # The same frames with a mismatch ten times smaller make no line: two things are needed at once.
    assert hard.report(mismatch=0.002, moon=moon)['verdict'] != 'FAIL'
    # It says what it tried and what it cannot see.
    assert bad['tested'] == ['random 1', 'random 2', 'time'] and 'inside a frame' in bad['not_tested']


def test_a_broad_handover_is_reported_and_a_change_of_grain_warns():
    from ael import seams
    n, shape = 8, (120, 200)
    x = np.mgrid[:shape[0], :shape[1]][1].astype(np.float32)
    # The later half of the frames takes over from the earlier half across 24 px, smoothly: a soft bend, not a line.
    late = (1 - np.cos(np.pi * np.clip((x - 88) / 24, 0, 1))) / 2
    trace = seams.Provenance(shape, n, random=0)
    for k in range(n):
        trace.add(k, (1 - late if k < n // 2 else late) + 1e-3)
    r = trace.report()
    assert r['verdict'] == 'PASS' and r['lines_found'] == 0 and r['step_judged_px'] == 1
    assert r['peaks']['time|4 px'] > 10 * r['peaks']['time|1 px'] > 0 and r['largest_fold'] == r['peaks']['time|1 px']
    # The same handover within 2 px is a line.
    sharp = np.clip((x - 99) / 2, 0, 1)
    trace = seams.Provenance(shape, n, random=0)
    for k in range(n):
        trace.add(k, (1 - sharp if k < n // 2 else sharp) + 1e-3)
    assert trace.report()['verdict'] == 'FAIL'
    # Seven of eight frames end along a column: the light may agree, but the grain changes there.
    trace = seams.Provenance(shape, n, random=0)
    for k in range(n):
        trace.add(k, np.ones(shape, np.float32) if k == 0 else (x < 100).astype(np.float32))
    r = trace.report(mismatch=1e-6)
    assert r['verdict'] == 'WARN' and r['passed'] is True
    assert any(w['kind'] == 'grain' and w['fold'] >= 7.9 for w in r['worst'])
    assert r['effective_frames']['min'] == 1.0 and r['effective_frames']['max'] == 8.0


def test_nothing_measured_is_not_a_pass():
    from ael import seams
    one = seams.Provenance((20, 30), 1)
    one.add(0, np.ones((20, 30)))
    r = one.report()
    assert r['verdict'] == 'NOT JUDGED' and r['passed'] is None
    two = seams.Provenance((20, 30), 2)
    two.add(0, np.zeros((20, 30)))
    raises(ValueError, two.report)                                       # a frame was never added
    two.add(1, np.zeros((20, 30)))
    r = two.report()
    assert r['verdict'] == 'NOT JUDGED' and r['passed'] is None and r['judged_pixels'] == 0
    # Data that is all within the first pixels beside missing data cannot be judged either.
    thin = seams.Provenance((20, 30), 2)
    w = np.zeros((20, 30)); w[9:12] = 1
    thin.add(0, w); thin.add(1, w)
    assert thin.report()['verdict'] == 'NOT JUDGED'
    raises(ValueError, lambda: two.add(1, np.zeros((20, 30))))           # twice the same frame
    raises(ValueError, lambda: seams.Provenance((4, 4), 3, exposure=[1, 0, 1]))
    raises(ValueError, lambda: seams.judge({}, np.ones((4, 4), bool), -1))
    # On an image: no data beside the Moon, or no threshold, is NOT JUDGED; a flat image with a flat reference passes.
    flat = np.ones((300, 300), np.float32)
    moon = (150.0, 150.0, 80.0)
    r = seams.limb_folds(flat, moon, valid=np.zeros((300, 300), bool))
    assert r['verdict'] == 'NOT JUDGED' and r['passed'] is None and r['samples_judged'] == 0
    assert seams.limb_folds(flat, moon, relative=False)['verdict'] == 'NOT JUDGED'
    r = seams.limb_folds(flat, moon, relative=False, reference_arc=(0, 90))
    assert r['verdict'] == 'PASS' and r['samples_judged'] > 0 and r['judged_fraction'] > .99
    r = seams.limb_folds(flat, moon, relative=False, reference_arc=(0, 90), valid=np.arange(300)[None, :] < 150)
    assert r['verdict'] == 'NOT JUDGED' and 'reference arc' in r['note']


def test_the_bound_sees_a_swap_that_the_probes_miss():
    from ael import seams
    shape = (60, 80)
    x = np.mgrid[:shape[0], :shape[1]][1]
    # Frames 0 and 3 make the left half and frames 1 and 2 the right half: the mean time is the same on both sides.
    weights = [((x < 40) if k in (0, 3) else (x >= 40)).astype(np.float32) for k in range(4)]
    trace = seams.Provenance(shape, 4, random=0)
    for k, w in enumerate(weights):
        trace.add(k, w)
    blind = trace.report(mismatch=0.02)
    assert blind['verdict'] in ('PASS', 'WARN') and blind['peaks']['time|1 px'] < 1e-6
    bound = seams.share_turnover(weights)
    assert abs(float(bound[1].max()) - 1.0) < 1e-6                   # every share changes by a half: any fold up to the mismatch
    assert 0.02 * float(bound[1].max()) > seams.FOLD_FAIL
    # And it is a bound: no probe reads more, as the folds are measured (in any direction).
    trace, weights, _ = _by_hand(lambda d: d > 6, n=12, shape=(260, 260), radius=70.0)
    weights = [w[60:200, 60:200] for w in weights]
    part = seams.Provenance((140, 140), 12)
    for k, w in enumerate(weights):
        part.add(k, w)
    bound = seams.share_turnover(weights, steps=(1,))[1]
    inner = bound > 0
    assert inner.any()
    for m in part.probes().values():
        assert (seams.fold_maps(m, steps=(1,))[1] <= bound + 1e-5).all()
    # Shares that bend along the diagonals only (the corner where two tapers meet) have no second difference along
    # the rows or the columns, and the stack still folds there: the bound holds in every direction.
    y, x = np.mgrid[-7:8, -7:8].astype(np.float64)
    corner = [0.5 - 0.01 * x * y, 0.5 + 0.01 * x * y]
    trace = seams.Provenance(corner[0].shape, 2, random=0)
    for k, w in enumerate(corner):
        trace.add(k, w)
    bound = seams.share_turnover(corner, steps=(1,))[1]
    read = seams.fold_maps(trace.probes()['time'], steps=(1,))[1]
    assert read[7, 7] > 0.009 and abs(float(bound[7, 7]) - 0.01) < 1e-5 and (read <= bound + 1e-6).all()
    raises(ValueError, lambda: seams.share_turnover([]))


def _stack(root, name, frames, geometry, **stack):
    from ael.stack import stack_from_config
    p = root / f'{name}.json'
    p.write_text(json.dumps(dict(geometry=geometry, frames=frames,
                                 stack=dict(canvas='reference', base_instant='middle', empty_pixels='keep',
                                            moon_guard_px=2, limb_fade_px=4) | stack)))
    said = []
    r = stack_from_config(p, root / f'out_{name}', progress=said.append)
    return r, json.loads(Path(r['receipt']).read_text()), said


def test_the_stack_judges_its_own_weights_and_the_probe_is_its_error():
    from ael import seams
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, _ = _case(root, n=9, shift=12.0)
        clean, receipt, said = _stack(root, 'clean', frames, geometry)
        s = receipt['parameters']['seams']
        assert clean['seams']['verdict'] == s['verdict'] and s['frames'] == 9 and s['mismatch'] == 0.02
        assert receipt['gates']['no_seam_from_the_weights'] is s['passed']
        assert any(line.startswith('seams: ') for line in said)
        linear = np.load(clean['files']['linear'])
        frames_map = np.load(clean['files']['effective_frames'])
        assert frames_map.shape == linear.shape[:2] and 1 <= frames_map[np.isfinite(linear[..., 0])].min()
        assert frames_map.max() <= 9 + 1e-3 and Path(clean['files']['seams_png']).stat().st_size > 0
        # The frames now disagree by 2 % from the first to the last, in time order: the error of the stack is the
        # time probe, so its largest fold is the one that was predicted without looking at a pixel.
        m = 0.02
        wrong = [dict(f, flux_scale=1 / (1 + m * (k / 8 - .5))) for k, f in enumerate(frames)]
        tilted, _, _ = _stack(root, 'tilted', wrong, geometry)
        relative = np.load(tilted['files']['linear'])[..., 1] / linear[..., 1] - 1
        geo = json.loads(Path(clean['files']['geometry']).read_text())
        moon = (*geo['moon_xy'], geo['moon_radius_px'])
        measured = seams.judge({'time': relative / m}, np.isfinite(relative), m, moon=moon)['peaks']
        for step in (1, 2, 4):
            assert abs(measured[f'time|{step} px'] - s['peaks'][f'time|{step} px']) < 2e-5, step
        assert s['peaks']['time|1 px'] > 1e-4
        # A ramp that is almost a cut fails, with the advice in the words of the recipe; a wide one passes.
        cut, receipt, said = _stack(root, 'cut', frames, geometry, limb_fade_px=.05)
        assert cut['seams']['verdict'] == 'FAIL' and receipt['gates']['no_seam_from_the_weights'] is False
        assert any('limb_fade_px' in a for a in cut['seams']['what_to_do'])
        assert any('DO NOT FILTER IT YET' in line for line in said)
        wide, receipt, _ = _stack(root, 'wide', frames, geometry, limb_fade_px=12)
        assert wide['seams']['verdict'] == 'PASS' and receipt['gates']['no_seam_from_the_weights'] is True
        assert wide['seams']['largest_fold'] < cut['seams']['largest_fold'] / 3
        # Turned off, or with one frame, it is not judged and the receipt has no gate to show.
        off, receipt, said = _stack(root, 'off', frames, geometry, seams=False)
        assert off['seams']['verdict'] == 'NOT JUDGED' and 'no_seam_from_the_weights' not in receipt['gates']
        assert 'effective_frames' not in off['files'] and any('This is not a pass' in line for line in said)
        single, receipt, _ = _stack(root, 'single', frames[4:5], geometry)
        assert single['seams']['verdict'] == 'NOT JUDGED' and 'no_seam_from_the_weights' not in receipt['gates']
        for bad in (dict(frame_mismatch=0), dict(frame_mismatch=2), dict(seams='yes')):
            raises(ValueError, lambda: _stack(root, 'bad', frames, geometry, **bad))


def _ladder(root, *, n=8, radius=30.0, shape=(140, 180)):
    """Two exposures, sixteen times apart, of a corona whose inner part saturates the long one. The Moon stays put."""
    h, w = shape
    y, x = np.mgrid[:h, :w].astype(np.float64)
    sun = (90.0, 70.0)
    r = np.hypot(x - sun[0], y - sun[1])
    corona = 6000 * (25 / np.maximum(r, 5)) ** 1.2          # sixteen seconds saturate it out to 39 px
    truth = np.stack([corona * .8, corona, corona * .9], axis=-1)
    frames = []
    for k in range(n):
        exposure = 16.0 if k % 4 in (0, 3) else 1.0       # both exposures have the same mean time
        image = np.minimum(truth * exposure + 100, 60000.0)
        image[r <= radius] = 100
        np.save(root / f'l{k}.npy', image.astype(np.float32))
        frames.append(dict(path=f'l{k}.npy', kind='rgb', iso=100, exposure_s=exposure, black=100.0, white=60000.0,
                           reference_to_input=[[1, 0, 0], [0, 1, 0]], moon_xy=list(sun), moon_radius_px=radius,
                           time_s=float(k)))
    return frames, dict(shape=[h, w], sun_xy=list(sun), sun_radius_px=28.0, moon_xy=list(sun), moon_radius_px=radius)


def test_the_handover_between_exposures_is_followed_one_exposure_at_a_time():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry = _ladder(root)
        sudden, receipt, _ = _stack(root, 'sudden', frames, geometry)
        s = receipt['parameters']['seams']
        assert s['tested'] == ['exposure 1 s', 'exposure 16 s', 'random 1', 'random 2', 'time']
        # The Moon does not move, so nothing changes with time; the long exposure hands over within a pixel or two.
        assert s['peaks']['time|1 px'] < 1e-6 < s['peaks']['exposure 16 s|1 px']
        assert abs(s['peaks']['exposure 16 s|1 px'] - s['peaks']['exposure 1 s|1 px']) < 1e-6
        assert sudden['seams']['verdict'] in ('WARN', 'FAIL')
        assert any('handover' in a and 'gradual' in a for a in sudden['seams']['what_to_do'])
        gradual, receipt, _ = _stack(root, 'gradual', frames, geometry, handover='gradual', taper_start=.5)
        g = receipt['parameters']['seams']
        assert g['peaks']['exposure 16 s|1 px'] < s['peaks']['exposure 16 s|1 px'] / 3
        assert gradual['seams']['verdict'] == 'PASS'


def _corona(shape=(420, 420), moon=(210.0, 210.0, 120.0)):
    y, x = np.mgrid[:shape[0], :shape[1]].astype(np.float64)
    r = np.hypot(x - moon[0], y - moon[1])
    angle = np.degrees(np.arctan2(x - moon[0], -(y - moon[1]))) % 360          # clockwise from the top
    image = 1000 * (moon[2] / np.maximum(r, 1)) ** 2.5 * (1 + .1 * np.cos(np.radians(4 * angle)))
    return image, r - moon[2], angle, r > moon[2], moon


def test_a_line_along_the_limb_is_found_wherever_it_is():
    from ael import seams
    image, d, angle, valid, moon = _corona()
    clean = seams.limb_folds(image, moon, valid=valid)
    assert clean['verdict'] == 'PASS' and clean['passed'] is True and clean['steps_judged'] == [1]
    assert clean['judged_fraction'] > .9 and clean['judged'] == 'the image alone'
    # A step of half a percent, 9 px outside the limb, along 30 degrees that nobody was looking at. On the image
    # alone it is a candidate, with its place: the image cannot say whether a line is a seam or real structure.
    arc = (angle >= 200) & (angle < 230)
    marked = image * np.where(arc & (d > 9), 1.005, 1.0)
    found = seams.limb_folds(marked, moon, valid=valid)
    assert found['verdict'] == 'CANDIDATES' and found['passed'] is None and 'against' in found['note']
    top = found['worst'][0]
    assert top['level'] == 'strong' and top['step_px'] == 1 and abs(top['distance_px'] - 9) <= 1.5
    assert 198 <= top['at_deg'] <= 232 and abs(abs(top['fold']) - 0.005) < 0.0015 and top['arc_deg'] >= 20
    # With that arc left out nothing is found, and the report says what was left out.
    rest = seams.limb_folds(marked, moon, valid=valid, exclude_arcs=[(190, 240)])
    assert rest['verdict'] == 'PASS' and rest['exclude_arcs'] == [[190, 240]] and rest['judged_fraction'] > .9
    # A filter layer in its own units: the thresholds come from an arc accepted by eye.
    rng = np.random.default_rng(3)
    layer = .5 + .02 * rng.standard_normal(image.shape)
    layer_marked = layer + np.where(arc & (np.abs(d - 9) < .7), .03, 0)
    alone = seams.limb_folds(layer_marked, moon, valid=valid, relative=False, reference_arc=(0, 90))
    assert alone['verdict'] == 'CANDIDATES' and set(alone['steps_judged']) == {1, 2, 4}
    assert any(198 <= r['at_deg'] <= 232 and abs(r['distance_px'] - 9) <= 2 for r in alone['worst'] if r['level'] == 'strong')
    raises(ValueError, lambda: seams.limb_folds(np.ones((3, 3, 3, 3)), moon))
    raises(ValueError, lambda: seams.limb_folds(image, moon, against=image[:-1]))


def test_the_change_is_judged_and_real_structure_beside_the_limb_is_not():
    """A real image has real lines along the limb (here an arc of chromosphere twice as bright as the corona): the
    image alone cannot tell them from a seam, the change between two versions can."""
    from ael import seams
    image, d, angle, valid, moon = _corona()
    chromosphere = 1 + 1.0 * np.exp(-.5 * ((d - 5) / 1.5) ** 2) * ((angle >= 50) & (angle < 75))
    old = image * chromosphere
    arc = (angle >= 200) & (angle < 230)
    new = old * np.where(arc & (d > 9), 1.005, 1.0)
    # Alone, the real arc reads a hundred times more than the seam, and both are only candidates.
    alone = seams.limb_folds(new, moon, valid=valid)
    assert alone['verdict'] == 'CANDIDATES' and 48 <= alone['worst'][0]['at_deg'] <= 77 and abs(alone['worst'][0]['fold']) > .1
    # Against the other version, what both share cancels: the only line is the one the change made.
    change = seams.limb_folds(new, moon, against=old, valid=valid)
    assert change['verdict'] == 'FAIL' and change['passed'] is False and change['judged'] == 'the change against another version'
    assert change['lines_found'] >= 1 and all(198 <= r['at_deg'] <= 232 for r in change['worst'])
    top = change['worst'][0]
    assert top['introduced'] and abs(top['distance_px'] - 9) <= 1.5 and abs(abs(top['fold']) - 0.005) < 0.0015
    assert top['fold_new'] > top['fold_old'] and change['lines_removed'] == 0
    # The other way round it is a cure: nothing introduced, and the line is listed as removed.
    cure = seams.limb_folds(old, moon, against=new, valid=valid)
    assert cure['verdict'] == 'PASS' and cure['worst'] == [] and cure['lines_removed'] >= 1
    assert all(198 <= r['at_deg'] <= 232 and not r['introduced'] for r in cure['removed'])
    # The same image against itself: nothing at all, with the samples counted.
    same = seams.limb_folds(new, moon, against=new, valid=valid)
    assert same['verdict'] == 'PASS' and same['lines_found'] == 0 and same['lines_removed'] == 0 and same['samples_judged'] > 0
    # A weaker change is a warning, not a failure.
    faint = seams.limb_folds(old * np.where(arc & (d > 9), 1.0018, 1.0), moon, against=old, valid=valid)
    assert faint['verdict'] == 'WARN' and faint['passed'] is True
    # What is declared as not corona is left out like missing data, and then the image alone is clean.
    protect = (angle >= 44) & (angle < 81) & (d < 14)
    kept = seams.limb_folds(old, moon, valid=valid, protect=protect)
    assert kept['verdict'] == 'PASS' and kept['judged_fraction'] < alone['judged_fraction']
    # A filter layer in levels: the accepted arc is read on the version one compares against.
    rng = np.random.default_rng(3)
    layer = .5 + .02 * rng.standard_normal(image.shape)
    layer_new = layer + np.where(arc & (np.abs(d - 9) < .7), .03, 0)
    found = seams.limb_folds(layer_new, moon, against=layer, valid=valid, relative=False, reference_arc=(0, 90))
    assert found['verdict'] == 'FAIL' and all(196 <= r['at_deg'] <= 234 for r in found['worst'])
    assert seams.limb_folds(layer, moon, against=layer, valid=valid, relative=False, reference_arc=(0, 90))['verdict'] == 'PASS'


def test_a_line_that_changes_sign_and_a_distance_without_reference_do_not_pass():
    """Two ways a line got through: a bright line turned dark read as "removed", and a line at a distance where the
    accepted arc has no data had no threshold and its samples were counted as judged."""
    from ael import seams
    image, d, angle, valid, moon = _corona()
    arc = (angle >= 200) & (angle < 230)
    layer = .5 + .05 * np.cos(np.radians(3 * angle)) * np.exp(-d / 40) + .004 * np.sin(d / 1.7) * np.cos(np.radians(40 * angle))
    band = np.where(arc & (np.abs(d - 9) < .7), .03, 0)
    kw = dict(valid=valid, relative=False, reference_arc=(0, 90))
    turned = seams.limb_folds(layer - band, moon, against=layer + band, **kw)
    top = turned['worst'][0]
    assert turned['verdict'] == 'FAIL' and top['sign_flip'] and top['introduced'] and abs(top['distance_px'] - 9) <= 1.5
    assert all(198 <= r['at_deg'] <= 232 for r in turned['worst'] if r['level'] == 'FAIL')
    # The new line is as strong as the old one, not stronger: only its sign says that it is new.
    assert top['fold_new'] <= 1.01 * top['fold_old']
    # A faint residue of the other sign, under the threshold, is still a removal.
    cured = seams.limb_folds(layer - .002 * band, moon, against=layer + band, **kw)
    assert cured['verdict'] == 'PASS' and cured['lines_removed'] >= 1
    # In linear light too: a step of half a percent up that becomes half a percent down.
    stepped = arc & (d > 9)
    linear = seams.limb_folds(image * np.where(stepped, .995, 1.), moon, against=image * np.where(stepped, 1.005, 1.), valid=valid)
    assert linear['verdict'] == 'FAIL' and any(r['sign_flip'] for r in linear['worst'])
    # The accepted arc has no data from 14 to 26 px and a line is planted at 20 px, somewhere else: there is no
    # threshold for it. That is not judged, the note says where, and those samples are not counted.
    line = np.where(arc & (np.abs(d - 20) < .7), .03, 0)
    hole = valid & ~((angle < 90) & (d > 14) & (d < 26))
    seen = seams.limb_folds(layer + line, moon, against=layer, **kw)
    assert seen['verdict'] == 'FAIL' and any(abs(r['distance_px'] - 20) <= 1.5 for r in seen['worst'])
    blind = seams.limb_folds(layer + line, moon, against=layer, **dict(kw, valid=hole))
    assert blind['verdict'] == 'NOT JUDGED' and blind['passed'] is None and 'no data from' in blind['note']
    assert blind['worst'] == [] and blind['judged_fraction'] < .6 * seen['judged_fraction']
    # Leaving those distances out is a declared choice: then only what is left is judged, and the report says it.
    near = seams.limb_folds(layer + line, moon, against=layer, **dict(kw, valid=hole, reach_px=8))
    assert near['verdict'] == 'PASS' and near['reach_px'] == 8
    # Real data does this at the edge: the accepted arc starts a quarter of a pixel farther out than some other
    # corner. That distance is judged against the threshold of the nearest one, and the samples are counted...
    edge = valid & ~((angle < 90) & (d < 1))
    lean = seams.limb_folds(layer, moon, against=layer, **dict(kw, valid=edge))
    assert lean['verdict'] == 'PASS' and 0 < lean['samples_on_borrowed_threshold'] < .01 * lean['samples_judged']
    # ...and it is judged. Here the accepted arc starts three quarters of a pixel after the distance that is read:
    # every sample has a borrowed threshold, and a line planted on that distance fails.
    late = valid & ~((angle < 90) & (d < 1.5))
    low = np.where(arc & (np.abs(d - 3.5) < .7), .03, 0)
    only = seams.limb_folds(layer + low, moon, against=layer, **dict(kw, valid=late, from_px=3.5, reach_px=3.5))
    assert only['verdict'] == 'FAIL' and only['samples_judged'] == only['samples_on_borrowed_threshold'] > 2000
    assert all(r['distance_px'] == 3.5 and 198 <= r['at_deg'] <= 232 for r in only['worst'])
    same = seams.limb_folds(layer, moon, against=layer, **dict(kw, valid=late, from_px=3.5, reach_px=3.5))
    assert same['verdict'] == 'PASS' and same['samples_judged'] == only['samples_judged']
    # More than a pixel away from any distance with a reference, there is nothing to borrow.
    far = seams.limb_folds(layer, moon, against=layer, **dict(kw, valid=valid & ~((angle < 90) & (d < 3))))
    assert far['verdict'] == 'NOT JUDGED' and 'no data from' in far['note'] and far['worst'] == []


def test_the_command_reads_an_image_and_says_where():
    from ael import seams
    from ael.__main__ import main
    from ael.geometry import EclipseGeometry
    image, d, angle, valid, moon = _corona()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        EclipseGeometry(shape=image.shape, sun_xy=moon[:2], sun_radius_px=115.0, moon_xy=moon[:2],
                        moon_radius_px=moon[2]).to_json(root / 'geometry.json')
        np.save(root / 'clean.npy', np.where(valid, image, np.nan).astype(np.float32))
        marked = image * np.where((angle >= 200) & (angle < 230) & (d > 9), 1.005, 1.0)
        np.save(root / 'marked.npy', np.where(valid, marked, np.nan).astype(np.float32))
        base = ['--geometry', str(root / 'geometry.json')]
        assert main(['seams', '--input', str(root / 'clean.npy'), *base, '--out', str(root / 'clean')]) == 0
        report = json.loads((root / 'clean' / 'seams.json').read_text())
        assert report['verdict'] == 'PASS' and (root / 'clean' / 'limb_folds.png').stat().st_size > 0
        # Alone: candidates, and the command does not fail on them.
        assert main(['seams', '--input', str(root / 'marked.npy'), *base, '--out', str(root / 'marked')]) == 0
        report = json.loads((root / 'marked' / 'seams.json').read_text())
        assert report['verdict'] == 'CANDIDATES' and 198 <= report['worst'][0]['at_deg'] <= 232
        # Against the other version: the change is judged, and a line that it introduced fails the command.
        assert main(['seams', '--input', str(root / 'marked.npy'), '--against', str(root / 'clean.npy'), *base,
                     '--out', str(root / 'change')]) == 1
        report = json.loads((root / 'change' / 'seams.json').read_text())
        assert report['verdict'] == 'FAIL' and 198 <= report['worst'][0]['at_deg'] <= 232 and report['against']
        assert main(['seams', '--input', str(root / 'clean.npy'), '--against', str(root / 'marked.npy'), *base,
                     '--out', str(root / 'cure')]) == 0
        report = json.loads((root / 'cure' / 'seams.json').read_text())
        assert report['verdict'] == 'PASS' and report['lines_removed'] >= 1
        # A layer in levels without an accepted arc cannot be judged, and that is not a pass either.
        np.save(root / 'layer.npy', np.full(image.shape, .5, np.float32))
        assert main(['seams', '--input', str(root / 'layer.npy'), *base, '--levels', '--out', str(root / 'layer')]) == 2
        assert json.loads((root / 'layer' / 'seams.json').read_text())['verdict'] == 'NOT JUDGED'
        assert seams.FOLD_FAIL == 0.003 and seams.FOLD_WARN == 0.001 and seams.DEFAULT_MISMATCH == 0.02


def test_each_level_of_entry_is_split_among_the_frames_that_reached_it():
    from ael.stack import entry_shares
    # Every frame fully in: the weights that give the least noise.
    assert np.allclose(entry_shares(np.array([[1.], [2.], [5.]]), np.ones((3, 1)))[:, 0], [1 / 8, 2 / 8, 5 / 8])
    # A frame that comes in where two are settled gets its level times the share it would have, however heavy it is.
    for heavy in (1., 400.):
        s = entry_shares(np.array([[1.], [1.], [heavy]]), np.array([[1.], [1.], [.25]]))[:, 0]
        assert abs(s[2] - .25 * heavy / (2 + heavy)) < 1e-12 and abs(s.sum() - 1) < 1e-12
    # Frames with equal levels can be sorted either way (three equal weights at 1, 1/2, 1/2).
    assert np.allclose(entry_shares(np.ones((3, 1)), np.array([[1.], [.5], [.5]]))[:, 0], [2 / 3, 1 / 6, 1 / 6])
    one = entry_shares(np.ones((3, 1)), np.array([[1.], [.5 + 1e-9], [.5]]))
    other = entry_shares(np.ones((3, 1)), np.array([[1.], [.5], [.5 + 1e-9]]))
    assert np.abs(one - other).max() < 1e-8
    # Shares are positive, add up to one and move little when the levels move little, whatever the weights.
    rng = np.random.default_rng(1)
    w = rng.uniform(.01, 100, (9, 400))
    level = rng.uniform(0, 1, (9, 400))
    level[rng.integers(9, size=400), np.arange(400)] = 1
    s = entry_shares(w, level)
    assert np.allclose(s.sum(0), 1) and (s >= 0).all()
    moved = np.clip(level + 1e-6 * rng.standard_normal(level.shape), 0, 1)
    assert np.abs(entry_shares(w, moved) - s).max() < 1e-4
    # No weight, no share; and nothing where no frame has weight.
    assert entry_shares(np.array([[0.], [3.]]), np.ones((2, 1)))[:, 0].tolist() == [0.0, 1.0]
    assert entry_shares(np.zeros((2, 1)), np.ones((2, 1))).sum() == 0


def test_a_frame_that_ends_a_few_pixels_behind_a_burst_comes_in_by_its_own_ramp():
    """The border of a picture made of frames that drifted: the bursts reach farthest out, a long exposure ends a few
    pixels behind them. By the ratio of its ramp to theirs it took a good part of the pixel in its first pixels."""
    from ael.stack import edge_depths, edge_levels, entry_levels, entry_shares, smoothstep
    fade = 12.0
    x = np.arange(0, 60, 1.0)                                  # one row of the canvas, across its left border
    row = np.full_like(x, 1000.0)
    sensor = (2000, 4000)                                      # only its left edge is near
    for lag in (2.0, 3.0, 4.0):
        starts = [0.0, 0.3, 0.6, lag]                          # where each frame's sensor starts on the canvas
        exposure = np.array([1., 1., 1., 400.])[:, None]       # three short ones, and one 400 times longer
        depths = [edge_depths(x - s, row, sensor) for s in starts]
        held = np.array([d.min(0) >= 0 for d in depths])
        farthest = np.max(depths, axis=0)
        weight = exposure * held
        limb = np.ones_like(weight)                            # far from the Moon

        def long_one(level):
            share = entry_shares(weight, level)
            return (share / np.maximum(share.sum(0), 1e-30))[3]

        def fold(part):                                        # as the check: nothing within 3 px of missing data
            judged = np.convolve((~held.any(0)).astype(float), np.ones(7), 'same') == 0
            return float((np.abs(part[2:] - 2 * part[1:-1] + part[:-2]) * judged[1:-1]).max())

        new = long_one(entry_levels(limb, np.array([edge_levels(d, farthest, fade) for d in depths]), weight, exposure))
        ramps = np.array([np.prod(smoothstep(d, 0, fade), axis=0) * h for d, h in zip(depths, held)])
        old = long_one(np.where(ramps.max(0) > 0, ramps / np.maximum(ramps.max(0), 1e-30), 0))
        assert fold(new) < .045, (lag, fold(new))              # for frames 2 % apart: under 0.1 % of the light
        assert fold(old) > .06 and fold(old) > 1.9 * fold(new), (lag, fold(old), fold(new))   # 12, 9 and 7 % per px²
        assert abs(new[-1] - 400 / 403) < 1e-9                 # once every frame is in: the usual weights
        assert (np.diff(new[held[3]]) >= -1e-12).all()         # and it only comes in, it never steps back
    # Frames that end together are not held back: all have level 1 from their first pixel.
    depths = [edge_depths(x - 2.0, row, sensor)] * 3
    held = depths[0].min(0) >= 0
    level = np.array([edge_levels(d, depths[0], fade) for d in depths])
    assert np.allclose(level[:, held], 1)


def test_the_moon_has_one_size_and_the_stack_says_so_when_the_frames_do_not_agree():
    from ael.stack import coverage_from_config, moon_radius_report
    assert moon_radius_report([453.0, 453.4, 452.8])['warning'] is None
    told = moon_radius_report([452.8, 453.2, 443.1])
    assert not told['one_radius'] and told['spread_px'] == 10.1 and 'one size' in told['warning']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry = _ladder(root)
        ok, receipt, said = _stack(root, 'one', frames, geometry, base_instant='first', handover='gradual')
        assert receipt['gates']['one_moon_radius'] and not any(line.startswith('moon: ') for line in said)
        # The longest exposures are given a smaller Moon, as a fit of their overexposed limb would.
        longest = max(f['exposure_s'] for f in frames)
        small = [dict(f, moon_radius_px=f['moon_radius_px'] - (4 if f['exposure_s'] == longest else 0)) for f in frames]
        bad, receipt, said = _stack(root, 'two', small, geometry, base_instant='first', handover='gradual')
        assert not receipt['gates']['one_moon_radius'] and receipt['parameters']['moon_radius']['spread_px'] == 4
        assert any(line.startswith('moon: WARN') and 'moon_radius_px' in line for line in said)
        assert bad['seams']['what_to_do'][0].startswith('First of all: the frames give the Moon radii')
        assert bad['seams']['verdict'] != 'PASS'
        config = root / 'two.json'
        assert coverage_from_config(config)['advice'].startswith('FIRST: the frames give the Moon radii')


def _bursts(root, *, shape=(260, 300), radius=70.0, shift=14.0, mismatch=.06):
    """A totality as cameras take it: a burst of short exposures at each contact and a ladder up to 64 times longer in
    between. The Moon moves, the mount drifts (the border of the sensor ends elsewhere in every frame, and not along one
    line), a bright spot beside the limb burns the long exposures, and every frame has its own transparency (6 % from
    the dimmest to the brightest). Returns the frames, the geometry and the scene without the Moon."""
    h, w = shape
    sun = (150.0, 130.0)
    plan = [1, 1, 1, 1, 64, 64, 8, 64, 8, 64, 1, 1, 1, 1]
    n = len(plan)
    y, x = np.mgrid[:h, :w].astype(np.float64)

    def scene(xs, ys):
        r = np.hypot(xs - sun[0], ys - sun[1])
        spot = 1 + 30 * np.exp(-((xs - (sun[0] - radius - 6)) ** 2 + (ys - sun[1]) ** 2) / (2 * 3.0 ** 2))
        return 140 * (radius / np.maximum(r, 20)) ** 2.2 * spot

    frames = []
    for k, exposure in enumerate(plan):
        t = k / (n - 1)
        moon = (sun[0] + shift * (t - .5), sun[1] + .35 * shift * (t - .5))
        dx, dy = 2.5 * np.cos(1.7 * k), 2.5 * np.sin(2.3 * k)
        xs, ys = x + dx, y + dy                                   # where each native pixel looks, on the canvas
        light = scene(xs, ys)
        gain = 1 + mismatch * (((k * 7) % n) / (n - 1) - .5)
        image = np.minimum(np.stack([light * .8, light, light * .9], -1) * exposure * gain + 100, 60000.0)
        image[np.hypot(xs - moon[0], ys - moon[1]) <= radius] = 100
        np.save(root / f'b{k}.npy', image.astype(np.float32))
        frames.append(dict(path=f'b{k}.npy', kind='rgb', iso=100, exposure_s=float(exposure), black=100.0, white=60000.0,
                           reference_to_input=[[1, 0, -dx], [0, 1, -dy]], moon_xy=[moon[0] - dx, moon[1] - dy],
                           moon_radius_px=radius, time_s=float(k)))
    geometry = dict(shape=[h, w], sun_xy=list(sun), sun_radius_px=radius - 3,
                    moon_xy=[sun[0] - shift / 2, sun[1] - .35 * shift / 2], moon_radius_px=radius)
    return frames, geometry, scene(x, y)


def test_a_long_exposure_that_comes_in_among_short_ones_needs_its_share_and_not_a_wider_ramp():
    from ael import seams
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, truth = _bursts(root)
        recipe = dict(base_instant='first', handover='gradual', taper_start=.5, limb_fade_px=12)
        h, w = geometry['shape']
        y, x = np.mgrid[:h, :w].astype(np.float64)
        border = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
        off_the_spot = np.hypot(x - (geometry['sun_xy'][0] - geometry['moon_radius_px'] - 6), y - geometry['sun_xy'][1]) > 25

        def read(run):
            s = json.loads(Path(run['receipt']).read_text())['parameters']
            near = [r for r in s['seams']['worst'] if r.get('outside_limb_px', 1e9) < 60]
            geo = json.loads(Path(run['files']['geometry']).read_text())
            limb = np.hypot(x - geo['moon_xy'][0], y - geo['moon_xy'][1]) - geo['moon_radius_px']
            relative = np.load(run['files']['linear'])[..., 1] / truth - 1
            ok = np.isfinite(relative)
            fold = seams.fold_maps(np.where(ok, relative, np.nan), ok)[1]
            zone = ok & (limb > 5) & (limb < 40) & off_the_spot
            return s, near, float(fold[zone].max()), float(np.median(relative[zone]))

        # With a ramp of the weight the stack fails, and a ramp three or six times wider does not cure it.
        by_weight = {}
        for fade in (4, 12, 24):
            run, _, said = _stack(root, f'weight{fade}', frames, geometry, **(recipe | dict(limb_fade_px=fade)))
            s, near, on_image, _ = read(run)
            assert s['seams']['verdict'] == 'FAIL' and s['entry'] == dict(method='weight')
            assert max(r['fold'] for r in near if r['kind'] == 'fold') > .01
            assert any('stack.entry' in a and '"share"' in a for a in s['seams']['what_to_do'])
            by_weight[fade] = (run, s, near, on_image)
        folds = {fade: max(r['fold'] for r in v[2] if r['kind'] == 'fold') for fade, v in by_weight.items()}
        assert folds[24] > .6 * folds[4]
        assert any(r['length_px'] >= 250 for r in by_weight[12][1]['seams']['worst'] if r.get('outside_limb_px', 0) >= 60)
        # By its share: no failing line beside the limb, in what the stack predicts and in the picture itself.
        run, _, said = _stack(root, 'share', frames, geometry, entry='share', **recipe)
        s, near, on_image, flux = read(run)
        assert s['entry']['method'] == 'share' and s['entry']['pixels_where_a_frame_comes_in'] > 10000
        short, _, _ = _stack(root, 'share4', frames, geometry, entry='share', **(recipe | dict(limb_fade_px=4)))
        assert any('limb_fade_px' in a and '12' in a for a in short['seams']['what_to_do'])
        assert not any(r['level'] == 'FAIL' for r in near)
        assert max(r['fold'] for r in near if r['kind'] == 'fold') < folds[12] / 5
        assert on_image < by_weight[12][3] / 4 and by_weight[12][3] > .008
        assert s['seams']['verdict'] != 'FAIL' and not any(r.get('outside_limb_px', 0) >= 60 for r in s['seams']['worst'])
        assert abs(flux) < .03                                   # the light is the scene's, within what the frames disagree
        # At the edges of the sensors all the frames end together: the ring where some frame has no data is left empty.
        assert s['entry']['edges'] == 'common' and s['entry']['pixels_left_without_data_at_the_border'] > 500
        kept = np.load(run['files']['valid'])
        assert not kept[border < 2].any() and kept[(border > 4) & (border < 20)].all()
        assert any('where not every frame has data' in line for line in said)
        # With every frame coming in from its own edges the ring has data, and the corners keep short lines.
        own, _, _ = _stack(root, 'own', frames, geometry, entry='share', edges='own', **recipe)
        o = json.loads(Path(own['receipt']).read_text())['parameters']
        assert o['entry']['edges'] == 'own' and np.load(own['files']['valid'])[border < 2].any()
        assert any(r.get('outside_limb_px', 0) >= 60 for r in o['seams']['worst'])
        # A frame that points elsewhere is not a drift: the common field would be most of the picture lost.
        away = [dict(f) for f in frames]
        away[5] = dict(away[5], reference_to_input=[[1, 0, away[5]['reference_to_input'][0][2] - 60], [0, 1, 0]])
        try:
            _stack(root, 'away', away, geometry, entry='share', **recipe)
        except ValueError as error:
            assert 'points' in str(error) and '"own"' in str(error) and not (root / 'out_away').exists()
        else:
            raise AssertionError('a frame that points elsewhere was accepted')
        assert any(line.startswith('seams, corona only: ') for line in said)
        assert s['seams']['corona']['map'] == 'made from this stack' and 'no_seam_in_the_corona' in json.loads(
            Path(run['receipt']).read_text())['gates']
        # Where every frame is fully in, nothing changed: the weights of the least noise.
        settled = (np.hypot(x - geometry['sun_xy'][0], y - geometry['sun_xy'][1]) > geometry['moon_radius_px'] + 45) & (border > 22)
        a, b = np.load(run['files']['weight']), np.load(by_weight[12][0]['files']['weight'])
        assert np.allclose(a[settled], b[settled], rtol=1e-6)
        assert np.allclose(np.load(run['files']['linear'])[settled], np.load(by_weight[12][0]['files']['linear'])[settled],
                           rtol=1e-5, equal_nan=True)
        # The frames are measured: they disagree by more than is assumed, the verdict uses that and says what to do.
        m = s['frame_mismatch']
        assert m['assumed'] == .02 and .03 < m['measured'] < .09 and m['used'] == m['measured']
        assert any('match_frames' in a for a in s['seams']['what_to_do'])
        # Matched to the stack of all first, the ones that could be measured agree, and the picture is closer to the scene.
        run, _, said = _stack(root, 'matched', frames, geometry, entry='share', match_frames=True, **recipe)
        s, near, matched_on_image, flux = read(run)
        m = s['match_frames']
        assert m['applied'] is True and m['frames_matched'] >= 6 and m['frames_matched_by_one_scale'] >= 6
        assert m['frames_left_as_they_are'] == 0 and .03 < m['measured_before'] < .09
        assert s['frame_mismatch']['measured'] < .01 and s['frame_mismatch']['used'] == .02
        assert any(line.startswith('frames matched: ') for line in said) and abs(flux) < .03
        # A frame that could not be matched still disagrees as it did: the match earns nothing for it in the verdict.
        from ael import stack as stack_module
        faint, stack_module.MATCH_SCALE_MIN_DN = stack_module.MATCH_SCALE_MIN_DN, 1e9
        try:
            run, _, said = _stack(root, 'unmatched', frames, geometry, entry='share', match_frames=True, **recipe)
        finally:
            stack_module.MATCH_SCALE_MIN_DN = faint
        s = json.loads(Path(run['receipt']).read_text())['parameters']
        assert s['match_frames']['frames_left_as_they_are'] >= 6
        assert s['frame_mismatch']['used'] == s['match_frames']['measured_before'] > .03
        assert s['frame_mismatch']['kept_from_before_the_match'] == s['frame_mismatch']['used']
        assert any('left as they are' in line for line in said)
        # Recipes that cannot be: an unknown entry, the share or the match with two bands, and more memory than allowed.
        for bad in (dict(entry='ramp'), dict(entry='share', band_sigma_px=6), dict(match_frames='yes'),
                    dict(match_frames=True, band_sigma_px=6)):
            raises(ValueError, lambda: _stack(root, 'bad', frames, geometry, **(recipe | bad)))
        limit, stack_module.ENTRY_MEMORY_GIB = stack_module.ENTRY_MEMORY_GIB, 1e-6
        try:
            raises(ValueError, lambda: _stack(root, 'big', frames, geometry, entry='share', **recipe))
            assert not (root / 'out_big').exists()
        finally:
            stack_module.ENTRY_MEMORY_GIB = limit


def test_what_is_not_corona_gets_its_own_verdict():
    from ael import seams
    shape = (80, 120)
    cut = np.zeros(shape, np.float32)
    cut[:, 60:] = 1
    trace = seams.Provenance(shape, 2, order=[0., 1.])
    trace.add(0, np.ones(shape, np.float32))
    trace.add(1, cut)                                            # the second frame starts all at once at column 60
    whole = trace.report()
    assert whole['verdict'] == 'FAIL' and 'corona' not in whole
    core = np.zeros(shape, bool)
    core[:, 55:66] = True                                       # ... where the picture is not corona
    both = trace.report(protect=core)
    assert both['verdict'] == 'FAIL' and both['corona']['verdict'] == 'PASS' and both['corona']['lines_found'] == 0
    assert both['corona']['left_out_pixels'] == int(core.sum())
    core[:40] = False                                           # half of the line is corona after all
    assert trace.report(protect=core)['corona']['verdict'] == 'FAIL'
    raises(ValueError, lambda: trace.report(protect=core[:10]))
    # Weights that are decided once every frame is known add to the ones already given.
    late = seams.Provenance(shape, 2, order=[0., 1.])
    late.add(0, np.ones(shape, np.float32))
    late.add(1, np.zeros(shape, np.float32))
    where = np.flatnonzero(cut)
    late.add_at(where, np.stack([np.zeros(where.size, np.float32), np.ones(where.size, np.float32)]))
    assert np.array_equal(late.effective_frames(), trace.effective_frames())
    raises(ValueError, lambda: late.add_at(where, np.ones((3, where.size), np.float32)))


def _sensor_pair(root, *, n=256, offset=6., moon=(128.,128.), bayer=False):
    frames, geo = _ladder(root, n=2, shape=(n,n), radius=30.)
    geo.update(moon_xy=list(moon), sun_xy=list(moon))
    for k,f in enumerate(frames):
        dx = k*offset
        f.update(black=0., exposure_s=1., moon_xy=[moon[0]+dx, moon[1]],
                 reference_to_input=[[1,0,dx],[0,1,0]])
        a=np.full((n,n,3),200.,np.float32)
        if bayer:
            f.update(kind='bayer',pattern=[['R','G'],['G','B']])
            a=a[:,:,0]
        np.save(root/f['path'],a)
    return frames,geo


def test_match_uses_identical_pixels_even_at_partial_cells():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        frames,geo=_sensor_pair(root)
        a=np.load(root/'l1.npy')
        a[:,:6]=500
        np.save(root/'l1.npy',a)
        for canvas in ('reference','union'):
            run,_,_=_stack(root,canvas,frames,geo,canvas=canvas,entry='share',match_frames=True)
            data=np.load(run['files']['linear'])
            assert np.nanmax(abs(data-200)) < 1.e-4, np.nanmin(data)
        # Another partial cell, this time cut by saturation rather than the edge of a sensor.
        frames,geo=_sensor_pair(root,offset=0)
        a[:]=200
        a[:,51:56]=500
        np.save(root/'l0.npy',a)
        a[:,51:56]=60000
        np.save(root/'l1.npy',a)
        run,_,_=_stack(root,'saturation',frames,geo,entry='share',match_frames=True)
        data=np.load(run['files']['linear'])
        assert np.nanmax(abs(data[:,:50]-200)) < 1.e-4, np.nanmin(data)


def test_fill_cannot_leave_the_common_sensor_field():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        frames,geo=_sensor_pair(root,offset=-10.,moon=(34.,125.))
        for canvas in ('reference','union'):
            for match in (False,True):
                run,rec,_=_stack(root,canvas+str(match),frames,geo,canvas=canvas,entry='share',
                                 match_frames=match,empty_pixels='fill',moon_guard_px=8)
                valid=np.load(run['files']['valid'])
                filled=np.load(run['files']['limb_fill'])
                assert filled.any()
                assert not valid[:,:10].any(), int(filled[:,:10].sum())
                assert rec['parameters']['base_instant']['filled_from_frames_beside_their_limb']==filled.sum()


def test_half_pixel_edges_follow_the_interpolator_in_every_plane():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        frames,geo=_sensor_pair(root,offset=-.5,bayer=True)
        run,_,_=_stack(root,'cfa',frames,geo,entry='share')
        valid=np.load(run['files']['valid'])
        assert not valid[:,0].any() and valid[1:-1,1].all()
        frames,geo=_sensor_pair(root,offset=-.5)
        for f in frames:
            f['reference_to_input'][0][2]=-.5
        run,_,_=_stack(root,'rgb',frames,geo,entry='share',edges='own')
        assert np.load(run['files']['valid'])[:,0].all()


def test_coverage_profile_respects_observation_mask_and_physical_units():
    from ael.geometry import EclipseGeometry
    from ael.filterbank import make_filter
    g = EclipseGeometry(shape=(360,420),sun_xy=(204.,180.),sun_radius_px=83.)
    y,x=np.mgrid[:360,:420]
    r=g.radius_map()
    m=(np.hypot(x-219,y-181)>85)&(x>8)
    a=((1+.08*np.cos(9*np.arctan2(y-180,x-204)))*(85/np.maximum(r,1))**2).astype(np.float32)
    def layer(v,noise):
        return make_filter('nrgf',v,m,g,nrgf_sky_sigma=noise,_raw=True)[0]
    q=layer(a,.002)
    assert np.array_equal(np.isfinite(q),m)
    assert np.array_equal(q[m],layer(np.where(m,a,9000),.002)[m])
    assert np.allclose(q[m],layer(a*2,.004)[m],atol=2.e-5)
    assert np.std(q[m]) > .1


def test_constant_light_does_not_turn_into_texture_in_log_filters():
    from ael.geometry import EclipseGeometry
    from ael.filterbank import make_filter
    g = EclipseGeometry(shape=(300,360),sun_xy=(183.,153.),sun_radius_px=58.)
    a = np.full(g.shape, 12783., np.float32)
    m = g.radius_map()>60
    for name in ('wow','larson_sekanina_1','larson_sekanina_0.4'):
        layer,_,_ = make_filter(name,a,m,g)
        good = np.isfinite(layer)
        assert good.any() and not good[~m].any()
        assert np.ptp(layer[good]) < 1.e-6, name


def test_guard_is_in_reference_pixels_and_fill_has_support():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        frames,geo=_sensor_pair(root,offset=0)
        for f in frames:
            f.update(moon_xy=[64,64],moon_radius_px=15,
                     reference_to_input=[[.5,0,0],[0,.5,0]])
        run,_,_=_stack(root,'scale',frames,geo,moon_guard_px=4,limb_fade_px=12)
        valid=np.load(run['files']['valid'])
        assert not valid[128,162] and valid[128,163]
        run,rec,_=_stack(root,'fill',frames,geo,moon_guard_px=4,limb_fade_px=12,empty_pixels='fill',
                         entry='share',handover='gradual')
        filled=np.load(run['files']['limb_fill'])
        assert filled.any()
        for key in ('support','effective_frames','weight'):
            assert (np.load(run['files'][key])[filled]>0).all(),key
        assert np.all(np.load(run['files']['alpha'])[128,159:180]==1)
        assert not rec['parameters']['seams']['clean_pass']


def test_stop_sees_real_saturation_even_with_full_geometric_coverage():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        frames,geo=_sensor_pair(root,offset=0)
        for f in frames:
            p=root/f['path']
            image=np.load(p)
            image[125:132,159:162]=60000
            np.save(p,image)
        raises(ValueError,lambda: _stack(root,'stop',frames,geo,moon_guard_px=0,empty_pixels='stop'))
        receipt=json.loads((root/'out_stop/receipt.json').read_text())
        assert not receipt['gates']['no_empty_pixels_beside_base_moon']
        assert receipt['parameters']['base_instant']['planned_from_geometry']['empty_pixels']==0


def test_cancel_is_delivered_during_matching_before_stack_output():
    from ael.stack import stack_from_config
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        frames,geo=_sensor_pair(root)
        config=root/'recipe.json'
        config.write_text(json.dumps(dict(geometry=geo,frames=frames,stack=dict(
            match_frames=True,entry="share",empty_pixels="keep",base_instant="middle"))))
        def cancel(line):
            if line.startswith("match 2/2:"):
                raise InterruptedError("cancelled")
        raises(InterruptedError,lambda: stack_from_config(config, root/'out',progress=cancel))
        assert not (root/'out').exists()


def test_shared_sensor_edges_keep_exposure_shares_and_still_detect_clipping():
    """The light and exposure mix of a flat field reach the last observed pixel."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geo = _sensor_pair(root, offset=-1., bayer=True)
        geo.update(sun_radius_px=55., moon_radius_px=56.)
        for i, f in enumerate(frames):
            f.update(moon_radius_px=56., exposure_s=1. if i == 0 else .5, white=16000.)
            np.save(root/f['path'], np.full((256, 256), 5000*f['exposure_s'], np.float32))
        options = dict(entry='share', edges='common', handover='gradual', taper_start=.5, limb_fade_px=12)
        for canvas in ('reference', 'union'):
            for match in (False, True):
                run, rec, _ = _stack(root, canvas+str(match), frames, geo, canvas=canvas,
                                     match_frames=match, **options)
                s = rec['parameters']['seams']
                valid = np.load(run['files']['valid'])
                linear = np.load(run['files']['linear'])
                weight = np.load(run['files']['weight'])
                assert not valid[:, 0].any()
                assert valid[128, 255] and not valid[:, 256:].any() and np.all(linear[valid] == 5000)
                assert np.all(weight[128, 253:256] == 1.5)
                assert np.allclose(np.load(run['files']['effective_frames'])[128, 253:256], 1.8)
                assert s['corona']['verdict'] == 'PASS' and s['corona']['lines_found'] == 0
                assert s['mismatch'] == .02 and s['fail_at'] == .003
        # A real brightness transition still changes the mix of exposures inside the field.
        for f in frames:
            a = np.load(root/f['path'])
            a[52:191, 198:230] = 14500*f['exposure_s']
            np.save(root/f['path'], a)
        _, rec, _ = _stack(root, 'bright', frames, geo, **options)
        cor = rec['parameters']['seams']['corona']
        assert cor['verdict'] == 'FAIL' and any(r['level'] == 'FAIL' and
            192 < r['at_xy'][0] < 236 and 45 < r['at_xy'][1] < 198 for r in cor['worst'])


def test_partial_support_keeps_physical_losses_and_separates_green_phases():
    from ael.stack import _resample_frame, resample_frame
    pattern = np.array([['R', 'G'], ['G', 'B']])
    raw = np.full((16, 16), 100., np.float32)
    ratio = np.full_like(raw, .1)
    x = np.array([[0, 0, 4]], np.float32)
    y = np.array([[2, 3, 4]], np.float32)
    hot = [np.zeros((8, 8), bool) for _ in range(4)]
    common = np.ones_like(x, bool)

    def check():
        rgb, support, geo, taper, (edge, fraction) = _resample_frame(
            raw, ratio, pattern, x, y, hot, .8, common)
        assert np.array_equal(edge, [0, 1]) and np.all(geo == [[.5, .5, 1.]])
        old = resample_frame(raw, ratio, pattern, x, y, hot=hot)
        for actual, expected in zip((rgb, support, geo, taper), old):
            assert np.array_equal(actual, expected)
        return support, fraction

    support, fraction = check()
    assert np.all(support == [[.5, .5, 1.]]) and np.all(fraction == 1)
    # A missing half-footprint green phase counts as missing even beside a full green.
    hot[1][1, 0] = True
    support, fraction = check()
    assert support[0, 0] == .5 and fraction[0] == .5
    # Loss of half the remaining blue support disqualifies this frame at the edge,
    # even though its relative fraction alone would still be large enough.
    ratio[1, 1] = 1.
    support, fraction = check()
    assert support[0, 0] == .25 and fraction[0] == .5


def test_relative_support_at_all_four_edges_and_corners():
    from ael.stack import _resample_frame, _sensor_support
    for h, w in ((30, 32), (31, 33)):
        for pat in (None, np.array([['R','G'],['G','B']]), np.array([['G','B'],['R','G']])):
            a = np.full((h, w) if pat is not None else (h, w, 3), 500., np.float32)
            y, x = np.mgrid[:h, :w].astype(np.float32)
            for dx, dy in ((0, 0), (.5, -.5), (-.5, .5), (1, -1), (-1, 1), (.25, .75)):
                common = _sensor_support(x+dx, y+dy, (h, w), pat is not None)
                rgb, support, geo, _, (edge, fraction) = _resample_frame(
                    a, a/10000, pat, x+dx, y+dy, None, .8, common)
                assert np.array_equal(common, geo >= .5)
                wt = support.copy()
                wt.flat[edge] = fraction
                assert np.all(wt[common] == 1) and np.all(rgb[common] == 500.)
                assert not np.any(wt[~common] != support[~common])
