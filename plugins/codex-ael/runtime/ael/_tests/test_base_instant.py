"""The base instant: the Moon that the picture shows, and the corona left without clean data beside it."""
import json
import tempfile
from pathlib import Path

import numpy as np

from .test_develop import raises


def _case(root, *, n=5, shift=8.0, radius=30.0, shape=(120, 160)):
    """``n`` linear frames of a corona fixed on the canvas; the Moon moves ``shift`` px towards -x from the first to
    the last and always covers the Sun. No blur: a frame shows the true corona up to its own limb."""
    h, w = shape
    y, x = np.mgrid[:h, :w].astype(np.float64)
    sun = (80.0, 60.0)
    r = np.hypot(x - sun[0], y - sun[1])
    corona = 2000 * (25 / np.maximum(r, 5)) ** 2 * (1 + .2 * np.cos(6 * np.arctan2(y - sun[1], x - sun[0])))
    truth = np.stack([corona * .8, corona, corona * .9], axis=-1)
    frames = []
    for k in range(n):
        moon = (sun[0] + shift * (.5 - k / (n - 1)), sun[1])
        image = truth.copy()
        image[np.hypot(x - moon[0], y - moon[1]) <= radius] = 0
        np.save(root / f'f{k}.npy', (image * .01 + 100).astype(np.float32))
        frames.append(dict(path=f'f{k}.npy', kind='rgb', iso=100, exposure_s=.01, black=100.0, white=60000.0,
                           reference_to_input=[[1, 0, 0], [0, 1, 0]], moon_xy=list(moon), moon_radius_px=radius,
                           time_s=float(k)))
    geometry = dict(shape=[h, w], sun_xy=list(sun), sun_radius_px=28.0, moon_xy=list(sun), moon_radius_px=radius)
    return frames, geometry, truth


def _write(root, name, frames, geometry, **stack):
    p = root / f'{name}.json'
    p.write_text(json.dumps(dict(geometry=geometry, frames=frames,
                                 stack=dict(canvas='reference', moon_guard_px=2, limb_fade_px=4, **stack))))
    return p


def test_stack_asks_for_the_base_instant_before_reading_a_frame():
    from ael.stack import stack_from_config
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, _ = _case(root)
        p = _write(root, 'none', frames, geometry)
        try:
            stack_from_config(p, root / 'out', progress=lambda *_: None)
            raise AssertionError('a stack without a base instant was accepted')
        except ValueError as exc:
            assert 'ASK THE USER' in str(exc) and '"middle"' in str(exc)
        assert not (root / 'out').exists()
        for bad in ('noon', {'position': float('nan')}, {'frame': 'absent.npy'}, {'frame': 9}, {'moon_xy': [1]}):
            raises(ValueError, lambda: stack_from_config(_write(root, 'bad', frames, geometry, base_instant=bad),
                                                         root / 'out', progress=lambda *_: None))


def test_coverage_says_where_the_first_instant_leaves_corona_without_data():
    from ael.stack import coverage_from_config
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, _ = _case(root)
        report = coverage_from_config(_write(root, 'first', frames, geometry, base_instant='first'))
        rows = {r['position']: r for r in report['base_instants']}
        # The Moon moves towards -x: with the first Moon as the base, the band is on the left (270 deg clockwise from
        # the top) and no later frame shows it clear of its limb; the middle leaves only the two sliding points.
        assert rows[0.0]['empty_pixels'] > 3 * rows[0.5]['empty_pixels'] > 0
        assert abs(rows[0.0]['empty_pixels'] - rows[1.0]['empty_pixels']) <= .05 * rows[0.0]['empty_pixels']
        assert report['fewest_empty_pixels']['base_instant'] == 'middle'
        mine = report['recipe']
        assert mine['empty_pixels'] == rows[0.0]['empty_pixels'] and mine['never_observed_pixels'] == 0
        assert any((a <= 270 <= b) if a < b else (270 >= a or 270 <= b) for a, b in mine['arcs_deg'])
        assert not any((a <= 90 <= b) if a < b else (90 >= a or 90 <= b) for a, b in mine['arcs_deg'])
        assert 'TELL THE USER' in report['advice'] and '"middle"' in report['advice']
        assert 1.5 < mine['max_width_px'] <= 2.0
        # A base instant given as a frame, a place along the path or a Moon is the same Moon.
        same = [coverage_from_config(_write(root, f's{k}', frames, geometry, base_instant=b))['recipe']['empty_pixels']
                for k, b in enumerate(({'frame': 'f0.npy'}, {'frame': 0}, {'position': 0}, {'moon_xy': frames[0]['moon_xy']}))]
        assert same == [mine['empty_pixels']] * 4


def test_empty_pixels_stop_keep_or_fill_with_the_frames_beside_their_limb():
    from ael.stack import stack_from_config
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, truth = _case(root)
        try:
            stack_from_config(_write(root, 'stop', frames, geometry, base_instant='first'), root / 'stop',
                              progress=lambda *_: None)
            raise AssertionError('corona without data beside the base Moon was accepted without a decision')
        except ValueError as exc:
            assert 'TELL THE USER' in str(exc) and '"fill"' in str(exc) and '"keep"' in str(exc)
        assert not (root / 'stop').exists()
        kept = stack_from_config(_write(root, 'keep', frames, geometry, base_instant='first', empty_pixels='keep'),
                                 root / 'keep', progress=lambda *_: None)
        empty = np.load(root / 'keep/empty.npy')
        receipt = json.loads((root / 'keep/receipt.json').read_text())
        info = receipt['parameters']['base_instant']
        assert empty.sum() == info['empty_pixels_found'] == info['planned_from_geometry']['empty_pixels'] > 0
        assert not receipt['gates']['no_empty_pixels_beside_base_moon'] and not np.load(root / 'keep/limb_fill.npy').any()
        assert np.isnan(np.load(root / 'keep/linear.npy')[empty]).all()
        assert kept['base_instant']['empty_pixels_left'] == int(empty.sum())
        # The Moon of the base instant is the one the next steps use.
        moon = json.loads((root / 'keep/geometry.json').read_text())
        assert np.allclose(moon['moon_xy'], frames[0]['moon_xy']) and moon['moon_radius_px'] == 30.0
        stack_from_config(_write(root, 'fill', frames, geometry, base_instant='first', empty_pixels='fill'),
                          root / 'fill', progress=lambda *_: None)
        filled = np.load(root / 'fill/limb_fill.npy')
        linear = np.load(root / 'fill/linear.npy')
        receipt = json.loads((root / 'fill/receipt.json').read_text())
        assert (filled == empty).all() and not np.load(root / 'fill/empty.npy').any()
        assert receipt['gates']['no_empty_pixels_beside_base_moon'] and receipt['gates']['nothing_outside_data']
        # Without blur the frames show the true corona up to their limb: the filled pixels are observed light.
        assert np.max(np.abs(linear[filled] / truth[filled] - 1)) < 1e-4
        assert (np.load(root / 'fill/alpha.npy')[filled] == 1).all() and np.load(root / 'fill/valid.npy')[filled].all()
        # What the stack had before stays as it was.
        before = np.load(root / 'keep/linear.npy')
        seen = np.isfinite(before).all(axis=-1)
        assert np.array_equal(before[seen], linear[seen])


def test_fill_cannot_give_what_every_frame_has_under_the_moon():
    from ael.stack import stack_from_config
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, _ = _case(root)
        # A base Moon 2 px before the first frame's: a sliver beside it is under the Moon in every frame.
        p = _write(root, 'early', frames, geometry, base_instant={'position': -.25}, empty_pixels='fill')
        stack_from_config(p, root / 'early', progress=lambda *_: None)
        info = json.loads((root / 'early/receipt.json').read_text())
        base = info['parameters']['base_instant']
        assert base['planned_from_geometry']['never_observed_pixels'] > 0
        assert base['empty_pixels_left'] == base['planned_from_geometry']['never_observed_pixels']
        assert not info['gates']['no_empty_pixels_beside_base_moon']


def test_limb_margin_warns_when_the_guard_is_inside_the_declared_loss_and_changes_no_pixel():
    from ael.stack import coverage_from_config, limb_margin, stack_from_config
    # A Gaussian blur of sigma 1.45 px takes 8.4 % of the light at 2 px and falls below half a percent at 3.8 px.
    m = limb_margin({'limb_loss': {'psf_sigma_px': 1.45}}, 2.0)
    assert m['checked'] and abs(m['loss_at_guard'] - .0839) < 1e-3 and m['recommended_moon_guard_px'] == 3.8
    assert 'at least 3.8' in m['warning'] and not m['extrapolated']
    assert limb_margin({'limb_loss': {'psf_sigma_px': 1.45}}, 4.0)['warning'] is None
    # A measured loss (9 %, 3 %, 1 % at 2, 3, 4 px) falls more slowly: past the last point the last decay goes on.
    m = limb_margin({'limb_loss': {'measured': [[2, .09], [3, .03], [4, .01]]}}, 4.0)
    assert m['recommended_moon_guard_px'] == 4.7 and m['extrapolated'] and 'at least 4.7' in m['warning']
    assert limb_margin({'limb_loss': {'measured': [[2, .09], [3, .03], [4, .01]]}}, 5.0)['warning'] is None
    flat = limb_margin({'limb_loss': {'measured': [[2, .02], [3, .02]]}}, 5.0)
    assert flat['recommended_moon_guard_px'] is None and 'measure farther out' in flat['warning']
    # Before the first measured point the first decay goes back, never beyond all the light.
    early = limb_margin({'limb_loss': {'measured': [[3, .1], [4, .01]]}}, 0.0)
    assert early['loss_at_guard'] == 1.0 and early['extrapolated']
    m = limb_margin({}, 2.0)
    assert not m['checked'] and m['warning'] is None and 'not declared' in m['note']
    for bad in (1.45, {'psf_sigma_px': 0}, {'psf_sigma_px': 1, 'measured': [[1, .1], [2, .01]]}, {'measured': [[2, .09]]},
                {'measured': [[3, .03], [2, .09]]}, {'measured': [[2, .01], [3, .03]]}, {'measured': [[2, 1.0], [3, .5]]},
                {'sigma': 1.45}):
        raises(ValueError, lambda: limb_margin({'limb_loss': bad}, 2.0))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        frames, geometry, _ = _case(root)
        plain = coverage_from_config(_write(root, 'c0', frames, geometry, base_instant='middle'))
        told = coverage_from_config(_write(root, 'c1', frames, geometry, base_instant='middle',
                                           limb_loss={'psf_sigma_px': 1.45}))
        assert not plain['limb_margin']['checked'] and 'limb margin' not in plain['advice']
        assert told['limb_margin']['warning'] and 'The limb margin' in told['advice']
        assert told['base_instants'] == plain['base_instants']
        # The stack warns and records it; it stacks the same pixels as without the declaration.
        said = []
        stack_from_config(_write(root, 's1', frames, geometry, base_instant='middle', empty_pixels='keep',
                                 limb_loss={'psf_sigma_px': 1.45}), root / 's1', progress=said.append)
        stack_from_config(_write(root, 's0', frames, geometry, base_instant='middle', empty_pixels='keep'),
                          root / 's0', progress=lambda *_: None)
        assert any(s.startswith('WARNING, the limb margin') for s in said)
        receipt = json.loads((root / 's1/receipt.json').read_text())
        assert receipt['gates']['moon_guard_beyond_declared_limb_loss'] is False
        assert receipt['parameters']['limb_margin']['recommended_moon_guard_px'] == 3.8
        assert 'moon_guard_beyond_declared_limb_loss' not in json.loads((root / 's0/receipt.json').read_text())['gates']
        assert np.array_equal(np.load(root / 's1/linear.npy'), np.load(root / 's0/linear.npy'), equal_nan=True)
        raises(ValueError, lambda: stack_from_config(_write(root, 'bad', frames, geometry, base_instant='middle',
                                                            limb_loss={'psf_sigma_px': -1}), root / 'bad',
                                                     progress=lambda *_: None))
        assert not (root / 'bad').exists()


def _blurred(root, moons, *, sigma=1.45, radius=40.0, shape=(160, 200)):
    """Frames of a corona blurred by a Gaussian of ``sigma`` px, the Moon zeroed BEFORE the blur, as a telescope sees
    it: the dark disc takes light from the corona beside it. Returns the frames and the blurred corona without Moon."""
    import cv2
    h, w = shape
    y, x = np.mgrid[:h, :w].astype(np.float64)
    sun = (100.0, 80.0)
    r = np.hypot(x - sun[0], y - sun[1])
    corona = 3000 * (40 / np.maximum(r, 5)) * (1 + .2 * np.cos(5 * np.arctan2(y - sun[1], x - sun[0])))
    blur = lambda a: cv2.GaussianBlur(a, (0, 0), sigma, borderType=cv2.BORDER_REFLECT)
    frames, images = [], []
    for k, mx in enumerate(moons):
        image = blur(corona * (np.hypot(x - mx, y - sun[1]) > radius))
        images.append(image)
        np.save(root / f'b{k}.npy', (np.repeat(image[..., None], 3, -1) * .01 + 100).astype(np.float32))
        frames.append(dict(path=f'b{k}.npy', kind='rgb', iso=100, exposure_s=.01, black=100.0, white=60000.0,
                           reference_to_input=[[1, 0, 0], [0, 1, 0]], moon_xy=[mx, sun[1]], moon_radius_px=radius,
                           time_s=float(k)))
    geometry = dict(shape=[h, w], sun_xy=list(sun), sun_radius_px=38.0, moon_xy=list(sun), moon_radius_px=radius)
    return frames, geometry, blur(corona), images, (x, y, sun, radius)


def test_a_blurred_limb_leaves_a_groove_inside_the_loss_and_the_frames_measure_it():
    import math
    from ael.stack import limb_loss_profile, limb_margin, stack_from_config
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Five frames whose limbs lie within 1 px of each other: their losses add up.
        frames, geometry, truth, _, (x, y, sun, radius) = _blurred(root, [100.5 - k * .25 for k in range(5)])
        depth = {}
        for guard in (2.0, 3.8):
            p = root / f'g{guard}.json'
            p.write_text(json.dumps(dict(geometry=geometry, frames=frames, stack=dict(
                canvas='reference', moon_guard_px=guard, limb_fade_px=4, base_instant='middle', empty_pixels='keep',
                limb_loss={'psf_sigma_px': 1.45}))))
            stack_from_config(p, root / f'g{guard}', progress=lambda *_: None)
            ratio = np.load(root / f'g{guard}/linear.npy')[..., 1] / truth
            beside = np.isfinite(ratio) & (np.hypot(x - 100, y - sun[1]) - radius < 12)
            depth[guard] = 1 - float(np.min(ratio[beside]))
        # The default guard leaves a groove of about a tenth of the light; past the loss of the declared blur, half a
        # percent at most.
        assert .07 < depth[2.0] < .13 and depth[3.8] < .006, depth
        # Two frames 16 px apart measure that loss with the photos alone, and give the same guard as the true blur.
        _, _, _, (near, clean), _ = _blurred(root, [108.0, 92.0])
        found = limb_loss_profile(near, clean, (108.0, sun[1], radius), (92.0, sun[1], radius))
        d, lost = np.array(found['measured']).T
        gauss = np.array([.5 * math.erfc(v / (1.45 * math.sqrt(2))) for v in d])
        assert np.all(np.abs(lost - gauss)[d >= 2] < .01) and np.all(np.diff(lost) <= 0)
        assert limb_margin({'limb_loss': {'measured': found['measured']}}, 2.0)['recommended_moon_guard_px'] == 3.8
        raises(ValueError, lambda: limb_loss_profile(near, clean, (108.0, sun[1], radius), (107.0, sun[1], radius)))
