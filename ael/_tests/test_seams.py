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
                                            **(dict(moon_guard_px=2, limb_fade_px=4) | stack)))))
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
