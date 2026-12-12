"""Portable filter recipes, independent of the historical project directories.

These are explicit general-purpose parameterisations, not byte-identical replays
of the author's manually finished image. All outputs preserve the observed domain.
"""
from __future__ import annotations
import numpy as np
from scipy.interpolate import LSQUnivariateSpline
from .radial import radial_quantile_rank
from . import filters as F
from .geometry import EclipseGeometry

ISO = {'achf_iso_01': ((2,4,8,16,32),3), 'achf_iso_04': ((1,2,4,8,16),1.5),
       'achf_iso_05': ((2,4,8,16,32,48),3), 'achf_iso_06': ((4,8,16,32,64),3)}
NAMES = ('nrgf','nrgf_log','rhef','rhef_upsilon','rhef_local60','rhef_local30',
         'achf_angular','achf_angular4','achf_angular8',*ISO,'mgn','wow','wow_edge_aware')
DEFAULTS = ('nrgf','wow_edge_aware','achf_iso_04')
# Structure-aware detail (since 1.4.1), from the survey of 30-10-2026: never in "all" nor in the defaults; a recipe
# lists them by name. hessian_ridge and noise_gate are ACHF iso 04 (the default detail layer) with one change each, so
# the yardstick of two optics can tell what the change brings; steerable_g2 and mmt are detail layers of their own, and
# coherence_diffusion smooths along coherent structure.
STRUCTURE = ('hessian_ridge','steerable_g2','mmt','noise_gate','coherence_diffusion')
# Since 1.4.2, three more layers outside "all" and the defaults, which the author tried on his 2026 image: NAFE
# (Druckmüller 2013), the SWAP filter above the limb (Seaton et al. 2023) and the Larson–Sekanina rotational gradient
# with Δθ = 1° and 0.4° (Larson & Sekanina 1984). The connectors do not offer any of EXTRA.
# Since 1.5.0, FNRGF (Druckmüllerová, Morgan & Habbal 2011): the layer the author keeps next to the NRGF on his 2026
# image. It is listed here, outside "all", only because the connectors announce "all" as sixteen layers.
EXTRA = STRUCTURE + ('nafe','swap','larson_sekanina_1','larson_sekanina_0.4','fnrgf')
# How a layer treats an edge of the data (the Moon, a protected core, the frame), since 1.5.0:
#   'unbiased' (default)  local references that lean less on the edge: the radial profile and the local RHEF measured
#                         in chain over cut annuli, local means by polynomial fit (ael.filters.local_fit);
#   'classic'             the operators as they were up to 1.4.2 (the connectors use these in 1.5.0). One layer is not
#                         the 1.4.2 one with either value: the NRGF, whose chain over cut annuli is anchored on the
#                         whole ones since 1.5.0 (a correction; see ael.radial._anchored_chain).
# The same in both: both WOW layers (the edge-aware one has no cure; a dense-kernel variant of the plain one is an
# option of wow_measured, not the default: docs/INNER_LIMIT.md says why) and the angular ACHF.
EDGES = ('unbiased','classic')
UNBIASED = ('rhef_local60','rhef_local30','mgn','hessian_ridge',*ISO)      # fnrgf has the chain with either value
LARSON_SEKANINA = {'larson_sekanina_1': 1.0, 'larson_sekanina_0.4': 0.4}     # Δθ in degrees
ALIASES = {'wow_bilateral': 'wow_edge_aware'}           # the name of the edge-aware WOW up to 1.3.4


def radial_log_residual(luminance, valid, geometry, *, partial_annuli='observed', whole_share=.90, cells=180):
    """Subtract a smooth cubic spline in ln r BEFORE isotropic high-pass.

    ``partial_annuli='chain'`` (since 1.5.0): the medians of the annuli that a hole (the Moon, a protected core) cuts
    depend on which sectors the hole hides; the curve followed them with its knots at 1.03 and 1.06 R☉ and rippled over
    the next stretches — rings around the Sun that a whitening layer amplifies. With ``'chain'`` the step from one cut
    annulus to the next is the median, over the 2° angular cells both have, of the difference of their cell medians,
    (wider cells on a small image, so that each holds eight pixels or more),
    and the steps are summed inwards from the first annulus with ``whole_share`` of its pixels or more. The same
    smooth curve with the same knots; the residual stays flat up to the limb. If no annulus is that whole, the
    medians are used as observed and the result says so.

    Ring medians are observations for a smooth fit, never a stepwise image to
    subtract. An off-centre Moon or a rectangular boundary cannot introduce a
    discontinuity in this profile. No output is produced outside observed data.

    A radially symmetric curve cannot follow a corona exactly: on the 2026 data it leaves ring-shaped residuals of
    up to about ±0.5–0.8 % in ln L between 3 and 9 R☉ (−0.5 % at 4.6–4.8 R☉, −0.7 % at 8.2; knots up to 6 R☉). Denser knots made it worse: the curve then
    follows the ripples of the ring medians and prints them on every angle. Layers that whiten coarse scales must
    therefore not turn such residuals into rings (see :func:`wow_measured`).
    """
    a = np.asarray(luminance, np.float32)
    m = valid & np.isfinite(a) & (a>0)
    r = geometry.radius_map()
    m &= r>0
    if m.sum()<64: raise ValueError('not enough positive observed pixels for radial profile')
    ri = np.floor(r[m]).astype(int)
    order = np.argsort(ri,kind='stable'); cnt = np.bincount(ri); cuts=np.r_[0,np.cumsum(cnt)]
    values=np.log(a[m])[order]
    bins=np.flatnonzero(cnt>=12)
    if len(bins)<8: raise ValueError('radial spline needs at least eight populated annuli')
    med=np.array([np.median(values[cuts[i]:cuts[i+1]]) for i in bins])
    # Use the measured mean ln(r), not ln(bin+.5): exact for power-law nulls even
    # where only a small angular fraction of an annulus is observed.
    lr_values=np.log(r[m].astype(np.float64))[order]
    lr=np.array([np.mean(lr_values[cuts[i]:cuts[i+1]]) for i in bins])
    chain=None
    if partial_annuli not in ('observed','chain'): raise ValueError("partial_annuli must be 'observed' or 'chain'")
    if partial_annuli=='chain':
        cov=cnt/(2*np.pi*(np.arange(len(cnt))+.5)); whole=np.flatnonzero((cov>=whole_share)&(cnt>=12))
        if not len(whole):
            chain=dict(chained_annuli=0,note=f'no annulus holds {whole_share:.0%} of its pixels: medians as observed')
        else:
            first=int(whole[0]); lv=np.log(a[m]); yy,xx=np.nonzero(m); inner=ri<=first+1
            cells=int(np.clip(2*np.pi*first/8,24,cells))     # at least eight pixels per cell on the first whole annulus
            ci=((np.arctan2(yy[inner]-geometry.sun_xy[1],xx[inner]-geometry.sun_xy[0])+np.pi)/(2*np.pi)*cells).astype(int)%cells
            k0=int(ri[inner].min()); nk=first+2-k0; key=(ri[inner]-k0)*cells+ci
            o=np.lexsort((lv[inner],key)); n=np.bincount(key,minlength=nk*cells); ini=np.r_[0,np.cumsum(n)][:-1]
            vs=lv[inner][o]; cmed=np.full(nk*cells,np.nan); good=n>=4; cmed[good]=vs[(ini+n//2)[good]]; cmed=cmed.reshape(nk,cells)
            cad=np.full(nk,np.nan); cad[first-k0]=med[bins==first][0]; chained=0
            for k in range(first-1,k0-1,-1):
                com=np.isfinite(cmed[k-k0])&np.isfinite(cmed[k+1-k0])
                if com.sum()<5: break
                cad[k-k0]=cad[k+1-k0]-np.median(cmed[k+1-k0][com]-cmed[k-k0][com]); chained+=1
            use=np.ones(len(bins),bool)
            for i,b in enumerate(bins):
                if b<first:
                    if b>=k0 and np.isfinite(cad[b-k0]): med[i]=cad[b-k0]
                    else: use[i]=False
            bins,med,lr=bins[use],med[use],lr[use]
            if len(bins)<8: raise ValueError('radial spline needs at least eight populated annuli')
            chain=dict(first_whole_annulus_px=first,chained_annuli=chained,first_annulus_px=int(bins[0]))
    # Fit about a measured log level. An exactly flat field then has an exactly
    # zero residual, so whitening cannot amplify round-off from the spline.
    centre=float(np.median(med))
    med=med.astype(np.float64)-centre
    candidates=np.log(geometry.sun_radius_px*np.array([1.03,1.06,1.10,1.15,1.22,1.32,1.45,1.65,1.95,2.4,3,3.8,4.8,6]))
    knots=[v for v in candidates if lr[3]<v<lr[-4]]
    # Avoid overparameterised/singular splines on small images, preserving a
    # smooth cubic (never falling back to unsmoothed ring medians).
    while True:
        try:
            fit=LSQUnivariateSpline(lr,med,knots,w=np.sqrt(cnt[bins]),k=3)
            break
        except ValueError:
            if not knots: raise
            knots=knots[::2] if len(knots)>1 else []
    ln=np.zeros(a.shape,np.float32); ln[m]=np.log(a[m])
    profile=fit(np.log(np.clip(r,np.exp(lr[0]),np.exp(lr[-1]))))
    out=np.where(m,(ln.astype(np.float64)-centre)-profile,np.nan).astype(np.float32)
    return out,dict(method='cubic spline in ln r fitted to annular log-luminance medians',
                    knots_rsun=(np.exp(knots)/geometry.sun_radius_px).tolist(),
                    annuli=len(bins),fit_rms=float(np.sqrt(np.mean((med-fit(lr))**2))),
                    **({} if chain is None else dict(partial_annuli='chain',**chain)))


def _smoother(edges):
    """The local Gaussian mean of a layer: the plain normalised one ('classic') or by local fit of order 2."""
    if edges=='classic': return F.normalized_gaussian
    return lambda a,m,sigma,min_support=.25: F.normalized_gaussian_fit(a,m,sigma,min_support,order=2)


def achf_isotropic(luminance, valid, geometry, *, sigmas=(1,2,4,8,16), outer_sigma=1.5, edges='classic'):
    """Isotropic ACHF: mean over ``sigmas`` of (residual − its Gaussian mean), then a light ``outer_sigma`` blur.
    ``edges='unbiased'`` (since 1.5.0): the radial profile in chain and every mean by local fit of order 2, so that
    the layer leaves no dark band along the limb (false-hole gate, 3–6 px: 3.0 spreads of the layer before, 0.59)."""
    if edges not in EDGES: raise ValueError(f'edges must be one of {EDGES}')
    residual, info=radial_log_residual(luminance,valid,geometry,partial_annuli='chain' if edges=='unbiased' else 'observed')
    m=np.isfinite(residual); mean=_smoother(edges)
    detail=np.zeros(residual.shape,np.float32)
    for s in sigmas:
        detail += (residual-mean(residual,m,s,min_support=.01))/len(sigmas)
    if outer_sigma:
        detail=mean(detail,m,outer_sigma,min_support=.01)
    detail[~m]=np.nan
    return detail,dict(**info,sigmas_px=list(sigmas),outer_sigma_px=outer_sigma,edges=edges)


def radial_rank(img, valid, geometry, sector_deg=None, bin_px=2, *, edges='classic'):
    """Continuous radial/sector quantile rank of positive observed luminance. ``edges='unbiased'`` (since 1.5.0):
    the cells whose angular window a hole cuts are measured in chain (:func:`ael.radial.radial_quantile_rank`)."""
    return radial_quantile_rank(img, valid, geometry, sector_deg, bin_px,
                                partial_windows='chain' if edges=='unbiased' and sector_deg is not None else 'observed')


_B3K = np.array([1, 4, 6, 4, 1], np.float32) / 16
_TAPS = [(dy, dx) for dy in range(-2, 3) for dx in range(-2, 3)]


def _rows_shifted(z, y0, y1, dy, dx, fill):
    """Rows y0:y1 of ``z`` read at (y + dy, x + dx); ``fill`` where that falls outside the frame (no reflected border)."""
    h, w = z.shape; out = np.full((y1 - y0, w), fill, z.dtype)
    a, b = max(y0 + dy, 0), min(y1 + dy, h); c, d = max(dx, 0), min(w + dx, w)
    if a < b and c < d: out[a - y0 - dy:b - y0 - dy, c - dx:d - dx] = z[a:b, c:d]
    return out


def _shifted(z, d, axis):
    """``z`` read at index + d along ``axis``; zero outside the frame."""
    out = np.zeros_like(z); n = z.shape[axis]
    if abs(d) >= n: return out
    src = [slice(None)] * 2; dst = [slice(None)] * 2
    src[axis] = slice(max(d, 0), n + min(d, 0)); dst[axis] = slice(max(-d, 0), n - max(d, 0))
    out[tuple(dst)] = z[tuple(src)]
    return out


def _b3_normalized(a, m, step):
    """Normalised B3 convolution at ``step`` over the observed pixels: the local power used to whiten a scale (a variance
    needs no symmetric taps)."""
    def conv(z):
        tmp = np.zeros_like(z)
        for kk, kv in zip(range(-2, 3), _B3K): tmp += kv * _shifted(z, kk * step, 0)
        out = np.zeros_like(z)
        for kk, kv in zip(range(-2, 3), _B3K): out += kv * _shifted(tmp, kk * step, 1)
        return out
    return conv(np.where(m, a, 0).astype(np.float32)) / np.maximum(conv(m.astype(np.float32)), 1e-20)


def _weighted_gaussian(x, w, sigma):
    """Gaussian mean of ``x`` with weights ``w``, zero outside the frame."""
    import cv2
    num = cv2.GaussianBlur((x * w).astype(np.float32), (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)
    den = cv2.GaussianBlur(w.astype(np.float32), (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)
    return num / np.maximum(den, 1e-6)


def _paired_b3_step(c, m, step, bilateral=False, guide=None, rows=128):
    """One à-trous B3 step over symmetric observed pairs: a tap counts only if its mirror tap is observed too, so the
    local mean never leans to one side of an edge of the data. With ``bilateral``, each tap is also weighted by
    exp(-(v - c)² / 2σ²), σ² the local variance of the tap differences; with ``guide``, those range weights come from the
    guide and the mean from ``c``. Returns (smoothed, observed share of the kernel, 1 where some pair is observed)."""
    h, w = c.shape; out = np.zeros_like(c); compl = np.zeros_like(c); pair = np.zeros_like(c)
    for y0 in range(0, h, rows):
        y1 = min(h, y0 + rows); ctr = c[y0:y1]; mc = m[y0:y1]; ctg = ctr if guide is None else guide[y0:y1]
        V, VG, VAL = {}, {}, {}
        for dy, dx in _TAPS:
            V[dy, dx] = _rows_shifted(c, y0, y1, dy * step, dx * step, 0)
            VG[dy, dx] = V[dy, dx] if guide is None else _rows_shifted(guide, y0, y1, dy * step, dx * step, 0)
            VAL[dy, dx] = _rows_shifted(m, y0, y1, dy * step, dx * step, False)
        G = {}
        for t in _TAPS:
            u = (-t[0], -t[1])
            G[t] = mc.astype(np.float32) if t == (0, 0) else G[u] if u in G else (VAL[t] & VAL[u] & mc).astype(np.float32)
        if bilateral:
            mo = np.zeros_like(ctr); mo2 = np.zeros_like(ctr); ma = np.zeros_like(ctr)
            for dy, dx in _TAPS:
                k = float(_B3K[dy + 2] * _B3K[dx + 2]); g = G[dy, dx]; dl = np.where(g > 0, VG[dy, dx] - ctg, 0)
                mo += k * g * dl; mo2 += k * g * dl * dl; ma += k * g
            mean = mo / np.maximum(ma, 1e-20); vv = np.maximum(mo2 / np.maximum(ma, 1e-20) - mean * mean, 1e-20).astype(np.float64)
        num = np.zeros_like(ctr); den = np.zeros_like(ctr); ks = np.zeros_like(ctr); kn = np.zeros_like(ctr)
        for dy, dx in _TAPS:
            k = float(_B3K[dy + 2] * _B3K[dx + 2]); g = G[dy, dx]; v = np.where(g > 0, V[dy, dx], 0)
            if (dy, dx) != (0, 0): kn += k * g
            if bilateral:                                       # in double precision, as the author's chain computed it
                vg = v if guide is None else np.where(g > 0, VG[dy, dx], 0)
                wt = k * g.astype(np.float64) * np.exp(-.5 * (ctg.astype(np.float64) - vg) ** 2 / vv)
            else:
                wt = k * g
            num += wt * (v - ctr); den += wt; ks += k * g
        out[y0:y1] = ctr + num / np.maximum(den, 1e-20); compl[y0:y1] = ks; pair[y0:y1] = kn > 0
    return out, compl, pair


def wow_edge_aware(img, valid, *, n_scales=8, guided=True, completeness=(.6, .995), noise_floor=0., noise_factors=None):
    """Edge-aware WOW, the default WOW layer since 1.3.5 (called WOW bilateral up to 1.3.4): the operator of the edge-aware
    WOW layer of the author's 2026 image, with the cure of issue #4. Edge-aware is the name Auchère et al. (2023) give to the
    variant of WOW whose smoothing uses range weights, a bilateral filter, to avoid halos at spikes and edges.

    Each B3 à-trous scale is smoothed over symmetric observed pairs with range weights (bilateral: taps across a strong
    edge count less), whitened by its local power, centred on its mean where its kernel is whole, and its local level is
    removed with a weighted Gaussian of min(150, max(32, 4·2^j)) px. From scale 3 up a scale enters with the observed
    share of its kernel, smoothstep from ``completeness[0]`` to ``completeness[1]``. Outside-frame taps are absent; no
    reflected border and no copied missing pixels.

    Issue #4 (Edu): range weights computed from the data being decomposed can turn faint fine detail next to stronger
    structure into its opposite. With ``guided`` (the default), the range weights of each scale come from a guide that
    does not contain the detail of that scale (the same step without range weights) and the mean still comes from the
    data. Measured: docs/VALIDATION_1.3.4.md and docs/VALIDATION_1.3.5.md. ``guided=False`` is the author's operator as it
    ran in 2026.

    ``noise_floor`` (since 1.5.0; 0 = off, the layer as before): each scale is divided by sqrt(local power +
    (noise_floor × noise of that scale)²) instead of by its local RMS alone, as :func:`wow_measured` does. Without a
    floor the whitening gives pure noise the same contrast as structure, everywhere (on the 2026 image nearly all the
    visible grain of the composite was this layer's). The pixel noise is measured on the image
    (:func:`ael.filters.noise_map`) and ``noise_factors`` are the factors of each scale relative to it
    (:func:`ael.filters.noise_factors`, measured where the noise dominates); by default those of white noise, which
    real stacks exceed at scales 1–3. A floor also lowers real detail that is no stronger than the noise: judge it
    with two independent half-stacks."""
    a = np.asarray(img, np.float32); m = valid & np.isfinite(a)
    if noise_floor < 0: raise ValueError('noise_floor must be non-negative')
    floor = None
    if noise_floor > 0:
        nf = F.STARLET_NOISE if noise_factors is None else np.asarray(noise_factors, np.float64)
        pix = F.noise_map(a, m)
        floor = lambda s: np.float32(noise_floor * nf[min(s, len(nf) - 1)]) * pix
    c = np.where(m, a, 0).astype(np.float32); out = np.zeros_like(c); lo, hi = completeness
    for s in range(n_scales):
        step = 2 ** s
        guide = np.where(m, _paired_b3_step(c, m, step)[0], 0).astype(np.float32) if guided else None
        nxt, compl, pair = _paired_b3_step(c, m, step, True, guide); nxt = np.where(m, nxt, 0).astype(np.float32)
        wave = np.where(m, c - nxt, 0).astype(np.float32)
        wave[np.abs(wave) <= 8 * np.finfo(np.float32).eps * np.maximum(np.abs(c), np.abs(nxt))] = 0
        power = np.maximum(_b3_normalized(wave * wave, m, step), 1e-20)
        if floor is not None: power = power + np.where(m, floor(s), 0) ** 2
        g = np.where(m & (compl > 0), wave / np.sqrt(power), 0).astype(np.float32)
        if s >= 3:
            q = np.clip((compl - lo) / (hi - lo), 0, 1); w = (q * q * (3 - 2 * q) * m).astype(np.float32)
        else:
            w = (m & (compl > 0)).astype(np.float32)
        whole = m & (compl >= .999)
        g = g - (float(np.mean(g[whole], dtype=np.float64)) if whole.any() else 0.)
        g = g - pair * _weighted_gaussian(g, w * pair, min(150., max(32., 4. * step)))
        out += w * g; c = nxt
    return np.where(m, out, np.nan).astype(np.float32)


wow_bilateral = wow_edge_aware                           # the name up to 1.3.4


def upsilon(q, low=.35, high=.35):
    """Upsilon redistribution of Gilly & Cranmer (2025, eq. 2): a gamma-like curve below the median and an
    inverted one above it, with its own exponent for each side (``low`` below 0.5, ``high`` above). It pulls the
    extremes of a rank image towards mid grey; 0.35 on both sides is the example of their Figure 3, and their
    suggested defaults for SDO/AIA are asymmetric. Continuous at 0.5; maps 0 to 0 and 1 to 1."""
    if not (np.isfinite(low) and np.isfinite(high) and low > 0 and high > 0):
        raise ValueError('Upsilon exponents must be finite and positive')
    q = np.asarray(q, np.float32)
    with np.errstate(invalid='ignore'):
        u = np.where(q < .5, .5*np.maximum(2*q, 0)**low, 1-.5*np.maximum(2-2*q, 0)**high)
    return np.where(np.isfinite(q), u, np.nan).astype(np.float32)


def display_detail(detail, valid, *, noise_floor=1e-5, scale_region=None):
    """Map signed detail to a display layer centred on 0.5: ``0.5 + 0.5·tanh(detail / (2.5·scale))``.

    ``scale`` is one robust spread (1.4826·MAD) for the whole layer, measured over ``scale_region`` when it is given
    and holds at least 1000 observed pixels (else over every observed pixel). A whole-image spread is dominated by the
    faint outer field when the sky is in the frame; see :func:`display_detail_rings` for layers whose detail grows by
    an order of magnitude towards the limb."""
    good=valid & np.isfinite(detail)
    if not good.any(): raise ValueError('filter produced no observed values')
    sel=good if scale_region is None or (good & scale_region).sum()<1000 else good & scale_region
    median=float(np.median(detail[sel]))
    scale=max(float(1.4826*np.median(np.abs(detail[sel]-median))),noise_floor)
    return (np.where(good,.5+.5*np.tanh(detail/(2.5*scale)),np.nan).astype(np.float32),
            dict(scale=scale,tanh=2.5,scale_region='given' if sel is not good else 'all observed pixels'))


def display_detail_rings(detail, valid, geometry, *, width_px=2., min_count=50, smooth=3, noise_floor=1e-5):
    """Map signed detail to a display layer with a level and a spread measured ring by ring (issue #9, Edu).

    Median and 1.4826·MAD in annuli of ``width_px`` around the Sun (each with at least ``min_count`` pixels),
    averaged over ``smooth`` consecutive annuli and interpolated linearly in r: continuous curves, no ring staircase.
    Beyond the first and last populated annulus, the end value. Then ``0.5 + 0.5·tanh((detail - level) / (2.5·spread))``.
    It keeps the high-pass detail next to the limb from saturating when one global spread is dominated by the faint
    outer field, and it equalises the contrast across radius, which is a presentation choice, as in an NRGF."""
    good=valid & np.isfinite(detail)
    if not good.any(): raise ValueError('filter produced no observed values')
    r=geometry.radius_map()
    rv=r[good]; k=np.floor(rv/width_px).astype(np.int32)              # 32-bit keys, one sorted copy of the detail
    cnt=np.bincount(k); rsum=np.bincount(k,weights=rv); del rv
    ds=detail[good].astype(np.float64)[np.argsort(k,kind='stable')]; del k
    start=np.concatenate([[0],np.cumsum(cnt)[:-1]]); sel=np.flatnonzero(cnt>=min_count)
    if len(sel)<3:                                       # too few populated annuli (a narrow wedge of data): the
        out,info=display_detail(detail,valid,noise_floor=noise_floor)            # whole-image display, said so
        return out,dict(info,display='one spread for the whole image (fewer than three populated annuli)')
    med=[];mad=[]
    for i in sel:
        seg=ds[start[i]:start[i]+cnt[i]]; md=np.median(seg)
        med.append(md); mad.append(1.4826*np.median(np.abs(seg-md)))
    del ds
    med,mad,rm=np.array(med),np.array(mad),rsum[sel]/cnt[sel]
    if smooth>1:
        ker=np.ones(smooth); norm=np.convolve(np.ones(len(med)),ker,'same')
        med=np.convolve(med,ker,'same')/norm; mad=np.convolve(mad,ker,'same')/norm
    level=np.interp(r,rm,med).astype(np.float32); spread=np.maximum(np.interp(r,rm,mad),noise_floor).astype(np.float32)
    out=np.where(good,.5+.5*np.tanh((detail-level)/(np.float32(2.5)*spread)),np.nan).astype(np.float32)
    return out,dict(display='level and spread per ring',ring_width_px=width_px,ring_min_count=min_count,
                    ring_smooth_annuli=smooth,display_annuli=int(len(sel)),tanh=2.5)


def _tangential_frame(valid, geometry, n_theta=1440):
    """Polar sampling around the Sun for :func:`_tangential_mean_removed` (computed once per layer)."""
    h,w=valid.shape; cx,cy=geometry.sun_xy; yy,xx=np.mgrid[0:h,0:w]
    r=np.hypot(xx-cx,yy-cy).astype(np.float32); ti=((np.arctan2(yy-cy,xx-cx)+np.pi)/(2*np.pi)*n_theta).astype(np.float32)
    del yy,xx
    nr=int(np.ceil(float(r[valid].max())))+2
    rr=np.arange(nr,dtype=np.float32)[:,None]; tt=np.linspace(-np.pi,np.pi,n_theta,endpoint=False,dtype=np.float32)[None,:]
    return dict(X=cx+rr*np.cos(tt),Y=cy+rr*np.sin(tt),r=r,ti=ti,n_theta=n_theta)


def _tangential_mean_removed(s, valid, frame, sigma_deg=10.):
    """``s`` minus its local mean along each circle around the Sun (Gaussian of ``sigma_deg`` degrees, normalised
    convolution over the observed pixels). A ring is constant along its circle and goes; a ray varies along it and
    stays."""
    from scipy import ndimage as ndi
    n=frame['n_theta']; ok=valid & np.isfinite(s); YX=[frame['Y'],frame['X']]
    # Every interpolation is normalised by the observed weight, so no unobserved zero is ever averaged in: polar samples
    # from the observed pixels, the mean along each circle from the observed samples (however short the observed arc,
    # with no switch), and back from the circles that have a mean.
    pw=ndi.map_coordinates(ok.astype(np.float32),YX,order=1,mode='constant')
    ps=ndi.map_coordinates(np.where(ok,s,0).astype(np.float32),YX,order=1,mode='constant')
    sig=sigma_deg/360*n
    num=ndi.gaussian_filter1d(ps,sig,axis=1,mode='wrap'); den=ndi.gaussian_filter1d(pw,sig,axis=1,mode='wrap')
    w=(den>1e-3).astype(np.float32); mean=np.where(w>0,num/np.maximum(den,1e-6),0).astype(np.float32)
    ext=lambda z: np.concatenate([z,z[:,:1]],1)
    bm=ndi.map_coordinates(ext(mean*w),[frame['r'],frame['ti']],order=1,mode='nearest')
    bw=ndi.map_coordinates(ext(w),[frame['r'],frame['ti']],order=1,mode='nearest')
    back=np.where(bw>1e-3,bm/np.maximum(bw,1e-6),0)
    return np.where(valid,s-back,0).astype(np.float32)


def wow_measured(img, valid, geometry, *, n_scales=6, noise_floor=3., noise_region_rsun=6., tangential_from=3,
                 tangential_sigma_deg=45., min_support=.01, pairs=True, edge_from=3, edge_completeness=(.95,.995),
                 starlet_kernel='atrous'):
    """WOW (wavelet-optimised whitening, Auchère et al. 2023) for layers of real stacks; the default WOW layer since
    1.3.4.

    * Each starlet scale is divided by its local RMS, floored at ``noise_floor`` × the noise of that scale. The noise
      of scales 1–3 is measured beyond ``noise_region_rsun`` (:func:`ael.filters.noise_factors`, relative to scale 0,
      which is taken as white; coarser scales already carry faint corona there and are extrapolated, half per scale):
      stacks have correlated noise (on the 2026 fusion, scales 1–3 carried 6–15 times what white noise would), and
      white-noise floors whiten it into coarse blotches. With 20 000 pixels or fewer there, or nothing left to measure
      once the region is eroded, white-noise factors are used, and ``noise_factors`` says so.
    * From scale ``tangential_from`` up, the local mean along each circle around the Sun is removed (Gaussian of
      ``tangential_sigma_deg``): the radial curve subtracted before (:func:`radial_log_residual`) leaves ring-shaped
      residuals that whitening would otherwise turn into rings; rays and loops vary along the circle and stay. The
      window is wide (45°): a local mean the size of a feature darkens the circle on both sides of it, and with 10° a
      compact bright knot left dark wings about three times deeper than without the step.
    * At an edge of the data (the Moon, an excluded band, the frame) the starlet averages symmetric observed pairs
      only, and from scale ``edge_from`` up each scale enters with the observed fraction of its B3 kernel, from
      ``edge_completeness[0]`` (absent) to ``edge_completeness[1]`` (whole), smoothstep. A kernel cut by the edge sees
      one side only: on the 2026 data that drew a level of up to ±6.6 % in the first 24 px outside the lunar band,
      of either sign from sector to sector. Away from every edge both steps change nothing.
    Measured on 2026 data (two independent half-stacks, the layer of one against the band-pass of the other): fine
    detail correlated at 0.77–0.84 with the data's own, 1.3–2.9 % of it inverted; coarse detail (6–24 px) about as plain
    WOW; no radial streaks in the noise (correlation lengths along and across the radius unchanged); ring level per
    0.05 R☉ within ±0.005 at 4.3–5.1 R☉, where plain WOW made a ring of −0.036. Limits and gates:
    docs/VALIDATION_1.3.4.md.

    ``starlet_kernel='dense'`` with ``edge_completeness=None`` (since 1.5.0; **an option, not what**
    :func:`make_filter` **uses**): the fade of the coarse scales near an edge is itself a change of regime at 16, 32
    and 64 px of every edge, and on the author's 2026 layer it showed as straight bands parallel to the limb; the
    dense-kernel starlet with a local plane (:func:`ael.filters.starlet`) needs no fade, and it is what his plain WOW
    layer uses since November 2026, on the residual of the radial profile in chain
    (``radial_log_residual(partial_annuli='chain')``; false-hole gate on his image, 3–6 px from the edge: 0.86 spreads
    of the layer with the fade, 0.33 without; accepted by eye). But on synthetic coronae whose truth is known, from 40 to 300 px per
    solar radius, the variant without the fade draws a level along the edge that the default does not (0.18–0.24 of
    the display range against 0.02–0.09 in the first 16 px, and three times the error against the same layer made
    with the data whole): a coarse coefficient computed from one side is biased, and the fade was hiding exactly
    that. The two measurements disagree, so the default stays the 1.3.4 operator."""
    a=np.asarray(img,np.float32); m=valid & np.isfinite(a)
    noise=F.noise_map(a,m,kernel=starlet_kernel)
    rs=geometry.rsun_map(); reg=m & (rs>noise_region_rsun)
    nf=F.noise_factors(a,m,reg,n_scales=n_scales,kernel=starlet_kernel) if reg.sum()>20000 else None
    white_why=None if nf is not None else 'fewer than 20 000 pixels beyond noise_region_rsun'
    if nf is not None and not (np.isfinite(nf).all() and (np.asarray(nf)<=50*F.STARLET_NOISE[:len(nf)]).all()):
        nf,white_why=None,'far-field noise not measurable (eroded away, clipped or quantised)'
    details,_=F.starlet(a,m,n_scales,min_support,pairs=pairs,kernel=starlet_kernel)
    frame=_tangential_frame(m,geometry) if tangential_from<n_scales else None
    out=np.zeros(a.shape,np.float32); mf=m.astype(np.float32)
    for j,d in enumerate(details):
        if edge_completeness is not None and j>=edge_from:
            lo,hi=edge_completeness; q=np.clip((F._atrous(mf,2**j)-lo)/(hi-lo),0,1)
            d=np.where(m,d*q*q*(3-2*q),np.nan).astype(np.float32)
        fj=nf[j] if nf is not None and j<len(nf) else F.STARLET_NOISE[min(j,len(F.STARLET_NOISE)-1)]
        p=F.normalized_gaussian(np.where(m,d*d,np.nan),m,2.*2**j,min_support)
        s=(d/np.maximum(np.sqrt(np.maximum(p,0)+(noise_floor*noise*fj)**2),1e-12)).astype(np.float32)
        if j>=tangential_from: s=_tangential_mean_removed(s,m,frame,tangential_sigma_deg)
        out+=np.where(m,s,0)
    out[~m]=np.nan
    return out,dict(noise_factors='measured' if nf is not None else 'white noise',white_noise_reason=white_why,
                    noise_factor_values=None if nf is None else [round(float(x),4) for x in nf],
                    noise_region_rsun=noise_region_rsun,tangential_from_scale=tangential_from,
                    tangential_sigma_deg=tangential_sigma_deg,symmetric_pairs=bool(pairs),starlet_kernel=starlet_kernel,
                    edge_completeness=None if edge_completeness is None else dict(from_scale=edge_from,
                                                                                 smoothstep=list(edge_completeness)))


def nafe_noise_sigma(luminance,valid,geometry,*,multiple=12.,region_rsun=4.,smooth_px=4.):
    """The sigma of NAFE: ``multiple`` times the pixel noise sigma_A, measured where the corona is faint (beyond
    ``region_rsun``, or the outermost fifth of the radii if that leaves fewer than 20 000 pixels) as 1.4826·MAD of the
    residual from a ``smooth_px`` normalised Gaussian. A 4 px blur keeps in the residual the 2–3 px grain of a
    registered stack, which the finest wavelet scale misses. Druckmüller (2013) puts sigma at 2–12 sigma_A; 12, the
    low-noise end, is the setting of the author's 2026 test layer (sigma_A ≈ 1 DN at 4–7 R☉, sigma = 12 DN)."""
    a=np.asarray(luminance,np.float32); m=valid & np.isfinite(a)
    rs=geometry.rsun_map(); reg=m & (rs>=region_rsun); where=f'r >= {region_rsun:g} R_sun'
    if reg.sum()<20000:
        reg=m & (rs>=np.quantile(rs[m],.8)); where='outermost fifth of the observed radii'
    sm=F.normalized_gaussian(a,m,smooth_px,min_support=.5)
    d=(a-sm)[reg & np.isfinite(sm)]
    sigma_a=1.4826*float(np.median(np.abs(d-np.median(d)))) if d.size else 0.
    sigma=multiple*sigma_a
    if not sigma>0:                                     # a noiseless input: any sigma gives the same layer (0.5 on a flat one)
        sigma=max(1e-6*float(np.max(np.abs(a[m]))),1e-12)
    return sigma,dict(sigma_A=sigma_a,noise_multiple=multiple,noise_region=where,noise_pixels=int(d.size),
                      noise_estimate=f'1.4826 MAD of the residual from a {smooth_px:g} px normalised Gaussian')


def red_excess_mask(rgb,valid,geometry,*,ratio=1.12,r_max_rsun=1.4,step_rsun=.01,dilate_px=6,min_count=200):
    """Prominences, by their colour (since 1.4.2): the pixels whose R/G exceeds ``ratio`` times the median R/G of
    the observed pixels in the same annulus of ``step_rsun`` around the Sun (from 1 to ``r_max_rsun`` R☉; an annulus
    with ``min_count`` pixels or fewer is skipped), dilated by an ellipse of ``dilate_px``. H-alpha makes a prominence
    red against the white corona. This is how the author's 2026 Larson–Sekanina layers kept prominences out of their
    input; :func:`ael.develop.filters_from_config` passes it to those layers as ``exclude``."""
    import cv2
    rgb=np.asarray(rgb,np.float32)
    if rgb.shape!=(*valid.shape,3): raise ValueError('rgb must be HxWx3 on the valid canvas')
    rs=geometry.rsun_map()
    sel=valid & (rs>=1.) & (rs<r_max_rsun) & np.isfinite(rgb).all(axis=-1) & (rgb[...,1]>0)
    iy,ix=np.nonzero(sel)
    q=rgb[iy,ix,0]/rgb[iy,ix,1]
    k=np.floor((rs[iy,ix]-1.)/step_rsun+1e-6).astype(np.int64)
    red=np.zeros(len(q),bool)
    for ring in np.unique(k):
        one=k==ring
        if one.sum()>min_count: red[one]=q[one]>ratio*np.median(q[one])
    out=np.zeros(valid.shape,np.uint8); out[iy[red],ix[red]]=1
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*dilate_px+1,2*dilate_px+1))
    return cv2.dilate(out,kernel)>0


def level_through_zones(layer, valid, weight, *, sigmas=(20., 60., 180.)):
    """The level of a Multiply layer carried through the protected core (since 1.5.0). ``weight`` is 1 in the core
    (:attr:`ael.zones.InnerZones.core`) and 0 outside; there the layer takes the mean of the unprotected observed pixels
    around (normalised Gaussian, the first of ``sigmas`` that reaches unprotected pixels). A Multiply layer centred on
    mid grey darkens whatever lies under it: transparent over a prominence, it would leave the prominence brighter than
    the corona around it. With its level and no detail, the core is darkened like its surroundings and nothing of the
    filter is drawn on it. Outside the core the layer is returned bit for bit; ``valid`` False outside the core stays
    NaN. ``weight`` must lie inside the observed data (the core of :func:`ael.zones.inner_zones` does): the level is
    written wherever it is above zero. Returns ``(layer, level)``."""
    import cv2
    a = np.asarray(layer, np.float32); wz = np.clip(np.asarray(weight, np.float32), 0, 1)
    ok = np.asarray(valid, bool) & np.isfinite(a)
    free = (ok * (1 - wz) ** 2).astype(np.float32)
    level = np.full(a.shape, np.nan, np.float32)
    for s in sigmas:
        num = cv2.GaussianBlur(np.where(ok, a, 0) * free, (0, 0), s, borderType=cv2.BORDER_CONSTANT)
        den = cv2.GaussianBlur(free, (0, 0), s, borderType=cv2.BORDER_CONSTANT)
        fill = ~np.isfinite(level) & (den > 1e-3)
        level[fill] = (num[fill] / den[fill])
        if np.isfinite(level[wz > 0]).all(): break
    out = np.where(wz > 0, wz * np.where(np.isfinite(level), level, a) + (1 - wz) * np.where(ok, a, np.where(np.isfinite(level), level, 0)), a)
    return np.where(ok | ((wz > 0) & np.isfinite(level)), out, np.nan).astype(np.float32), level


def larson_sekanina_layer(luminance,valid,geometry,delta_deg,*,exclude=None,limb_band_rsun=.035,fade_px=16.):
    """The Larson–Sekanina layer (since 1.4.2), as the author's 2026 test layers: (display layer in [0,1], 'overlay',
    effective parameters).

    The input is ln L of the observed pixels, without the band of ``limb_band_rsun`` next to the Moon (when the geometry
    has the Moon) and without ``exclude``: there, compact bright objects turned into saturated light and dark copies
    at ±Δθ. :func:`ael.filters.larson_sekanina` gives the gradient; it is shown as ``0.5 + 0.5·tanh(LS/s0)``, with one
    ``s0`` for the whole layer (the 99th percentile of |LS| between 1.1 and 2.5 R☉, divided by 1.2), and it fades to mid
    grey, which changes nothing in Overlay, over the last ``fade_px`` px before the edge of its domain, so that a
    texture does not stop dead there."""
    from scipy import ndimage as ndi
    a=np.asarray(luminance,np.float32)
    m=valid & np.isfinite(a) & (a>0)
    limb=excluded=0
    if geometry.moon_xy is not None and geometry.moon_radius_px is not None:
        band=(geometry.radius_map('moon')-geometry.moon_radius_px)<limb_band_rsun*geometry.sun_radius_px
        limb=int((m & band).sum()); m=m & ~band
    if exclude is not None:
        exclude=np.asarray(exclude,bool)
        if exclude.shape!=m.shape: raise ValueError('exclude does not match the canvas')
        excluded=int((m & exclude).sum()); m=m & ~exclude
    if not m.any(): raise ValueError('no positive observed luminance left for the Larson–Sekanina layer')
    ls,info=F.larson_sekanina(np.log(np.where(m,a/np.median(a[m]),1)),m,geometry,delta_deg)
    ok=np.isfinite(ls)
    if not ok.any(): raise ValueError('no pixel has both partners at ±Δθ inside the data')
    rs=geometry.rsun_map()
    sel=ok & (rs>1.1) & (rs<2.5)
    region='1.1–2.5 R☉'
    if sel.sum()<1000: sel,region=ok,'all its pixels (fewer than 1000 between 1.1 and 2.5 R☉)'
    s0=max(float(np.percentile(np.abs(ls[sel]),99))/1.2,1e-12)
    fade=np.clip(ndi.distance_transform_edt(np.pad(ok,1))[1:-1,1:-1]/fade_px,0,1)
    fade=fade*fade*(3-2*fade)
    q=np.where(ok,.5+.5*np.tanh(ls/s0)*fade,np.nan).astype(np.float32)
    moon=geometry.moon_xy is not None and geometry.moon_radius_px is not None
    return q,'overlay',dict(**info,input='ln L',limb_band_rsun=limb_band_rsun if moon else None,limb_band_pixels=limb,excluded_pixels=excluded,s0=s0,s0_region=region,
                            display='0.5 + 0.5 tanh(LS/s0), one s0 for the layer',fade_px=fade_px)


def swap_layer(luminance,valid,geometry):
    """The SWAP layer (since 1.4.2): (display layer in [0,1], 'normal', effective parameters). The filtered image
    ``I/F′`` of :func:`ael.filters.swap_filter` is shown as the paper shows it (eq. 2), with one adaptation: its fourth
    root, from 0.5 to 2.0, after ``I/F′`` is divided by its median over the observed pixels. The paper reads that range
    in SWAP's renormalised counts; dividing by the median keeps it from depending on the units of the input, and puts
    the median at 1 (0.33 of the layer). A Normal layer: a complete image to look at on its own (at 100 % it covers the
    layers below), not a detail layer to blend."""
    a=np.asarray(luminance,np.float32)
    m=valid & np.isfinite(a) & (a>0)
    if not m.any(): raise ValueError('no positive observed luminance')
    ratio,info=F.swap_filter(a,m,geometry)
    good=np.isfinite(ratio)
    median=float(np.median(ratio[good]))
    u=(np.where(good,ratio,median)/median)**.25
    q=np.where(good,np.clip((u-.5)/1.5,0,1),np.nan).astype(np.float32)
    return q,'normal',dict(**info,input='linear luminance',renormalised_by=median,
                           display='fourth root of (I/F′ over its median), shown from 0.5 to 2.0',
                           below_0_5=float((u[good]<.5).mean()),above_2_0=float((u[good]>2.).mean()))


def make_filter(name,luminance,valid,geometry,*,nrgf_sky_sigma=None,upsilon_curve=None,achf_display='rings',nafe_sigma=None,exclude=None,
                edges='unbiased',_raw=False):
    """Return (display layer in [0,1], blend mode, effective parameters).

    ``upsilon_curve`` (since 1.3.2): ``(low, high)`` exponents of the Upsilon curve of Gilly & Cranmer (2025) to
    apply to any RHEF layer, for example ``make_filter('rhef_local30', L, m, g, upsilon_curve=(.35, .35))``.
    ``'rhef_upsilon'`` is the whole-ring RHEF with ``(.35, .35)`` unless another curve is given. Any other filter
    with ``upsilon_curve`` is refused.

    ``achf_display`` (since 1.3.4): ``'rings'`` (default) maps every ACHF layer with a level and a spread per ring
    (:func:`display_detail_rings`, issue #9); ``'global'`` keeps the single whole-image spread of 1.3.3.

    ``nafe_sigma`` (NAFE only, since 1.4.2): the sigma of the noise gate in the units of ``luminance``; by default 12
    times the measured pixel noise (:func:`nafe_noise_sigma`).

    ``exclude`` (Larson–Sekanina only, since 1.4.2): pixels to leave out of the layer's input besides the band next to
    the Moon, which it always leaves out: compact bright objects, such as prominences (:func:`red_excess_mask`) or
    stars, that it would copy at ±Δθ.

    ``edges`` (since 1.5.0): ``'unbiased'`` (default) or ``'classic'`` (the operators of 1.4.2; the NRGF carries its
    corrected chain with either), see :data:`EDGES`.
    It changes the layers of :data:`UNBIASED` within some tens of pixels of an edge of the data and leaves them
    practically the same beyond (docs/INNER_LIMIT.md gives the figures; the 1.4.2 operators approximate Gaussians of
    12 px or more on a decimated grid, and the fits do not); the other layers ignore it. The lower-level functions
    (``achf_isotropic``, ``radial_rank``, ``ael.filters.mgn``, ``ridge_weight``) keep the 1.4.2 behaviour by default.

    Pass the luminance of the *clean* input and the support *without the core* of :func:`ael.zones.inner_zones`
    when the image has prominences: no operator should see them (``ael filters`` does it by itself)."""
    if edges not in EDGES: raise ValueError(f'edges must be one of {EDGES}')
    name=ALIASES.get(name,name)                         # 'wow_bilateral', the name up to 1.3.4
    if nafe_sigma is not None and name!='nafe': raise ValueError('nafe_sigma applies to the NAFE layer only')
    if exclude is not None and name not in LARSON_SEKANINA:
        raise ValueError('exclude applies to the Larson–Sekanina layers only')
    if name in STRUCTURE: return structure_filter(name,luminance,valid,geometry,edges=edges,_raw=_raw)
    if _raw and (name in LARSON_SEKANINA or name in ('swap','nafe')):
        raise ValueError(f'{name!r} has no separate display step: use make_filter')
    if name in LARSON_SEKANINA:
        return larson_sekanina_layer(luminance,valid,geometry,LARSON_SEKANINA[name],exclude=exclude)
    if name=='swap': return swap_layer(luminance,valid,geometry)
    a=np.asarray(luminance,np.float32)
    m=valid & np.isfinite(a)                          # the values NRGF needs no positive pixels (a subtracted sky)
    if name!='nrgf': m=m & (a>0)
    if name not in NAMES+('nafe','fnrgf'): raise ValueError(f'unknown filter {name!r}; choose from {NAMES + EXTRA}')
    if upsilon_curve is not None:
        if not name.startswith('rhef'): raise ValueError('upsilon_curve applies to RHEF layers only')
        if len(upsilon_curve)!=2: raise ValueError('upsilon_curve is (low, high)')
    if not m.any(): raise ValueError('no observed luminance' if name=='nrgf' else 'no positive observed luminance')
    if achf_display not in ('rings','global'): raise ValueError("achf_display is 'rings' or 'global'")
    info={}
    if name=='fnrgf':
        q,finfo=F.fnrgf(a,m,geometry,return_info=True)
        if _raw: return q,'multiply',dict(kind='signed detail in units of the local spread',**finfo)
        result,info=display_detail(q,np.isfinite(q))
        return result,'multiply',dict(**finfo,**info,input='L')
    if name=='nrgf' and nrgf_sky_sigma is not None:
        from .radial import coverage_nrgf
        q=coverage_nrgf(a,m,geometry,sky_sigma=nrgf_sky_sigma)
        meta=dict(input='L',partial_annuli='coverage',sky_sigma=nrgf_sky_sigma,experimental=True)
        if _raw: return q,'multiply',meta
        result,info=display_detail(q,np.isfinite(q))
        return result,'multiply',dict(**info,**meta)
    if name in ('nrgf','nrgf_log'):
        q=F.nrgf(np.log(np.maximum(a,1e-30)) if name=='nrgf_log' else a,m,geometry,
                 bin_px=2,min_count=12,smooth_bins=0,partial_annuli='chain')
        if _raw: return np.where(m,q,np.nan).astype(np.float32),'multiply',dict(kind='signed detail in units of the ring spread')
        result,info=display_detail(q,m)
        return result,'multiply',dict(**info,input='ln L' if name=='nrgf_log' else 'L',bin_px=2,smooth_bins=0,
                                           partial_annuli='chain',
                                           profile_evaluation='local cubic Hermite curve through nodes at the mean radius of each annulus')
    if name.startswith('rhef'):
        sector=60 if name.endswith('60') else 30 if name.endswith('30') else None
        q=radial_rank(a,m,geometry,sector,edges=edges)
        ups=upsilon_curve if upsilon_curve is not None else (.35,.35) if name=='rhef_upsilon' else None
        if ups is not None:
            q=upsilon(q,*ups)
        part='chain' if edges=='unbiased' and sector is not None else 'observed'
        if _raw: return q,'multiply',dict(kind='rank in [0, 1]',sector_deg=sector,upsilon=list(ups) if ups is not None else 1,partial_windows=part)
        return q,'multiply',dict(sector_deg=sector,bin_px=2,upsilon=list(ups) if ups is not None else 1,partial_windows=part,
                                 quantiles=257,statistics='continuous log-quantiles in radius and angle',
                                 image_smoothing=False,
                                 note='Multiply with a layer centred on 0.5 = a uniform darkening (1 - a/2) times a '
                                      'modulation symmetric about mid grey; ranking gives a 0.5 % gap the same '
                                      'contrast as a 15 % one, and Upsilon tempers both tails (docs/PAPER_AND_LIBRARY.md)')
    if name in ISO:
        sigmas,outer=ISO[name]
        q,info=achf_isotropic(a,m,geometry,sigmas=sigmas,outer_sigma=outer,edges=edges)
    elif name.startswith('achf_angular'):
        sr=4 if name.endswith('4') else 8 if name.endswith('8') else 0
        q=F.tangential_highpass(np.log(np.maximum(a,1e-30)),m,geometry,sigma_deg=1)
        if sr: q=F.normalized_gaussian(q,np.isfinite(q),sr,min_support=.01)
        info=dict(sigma_deg=1,smoothing_px=sr)
    elif name=='mgn':
        fit=2 if edges=='unbiased' else 0
        q=F.mgn(a,m,h=.7,min_support=.01,order=fit)
        if _raw: return np.where(m,q,np.nan).astype(np.float32),'overlay',dict(kind='MGN output before its display limits',h=.7,k=.7,gamma=3.2,local_fit_order=fit)
        lo,hi=np.nanpercentile(q[m],[1,99])
        q=np.where(m,np.clip((q-lo)/max(float(hi-lo),1e-12),0,1),np.nan)
        return q,'overlay',dict(display_limits=[float(lo),float(hi)],h=.7,k=.7,gamma=3.2,local_fit_order=fit)
    elif name=='nafe':
        if nafe_sigma is None: sigma,ninfo=nafe_noise_sigma(a,m,geometry)
        else: sigma,ninfo=float(nafe_sigma),dict(sigma_from='given')
        q,linfo=F.nafe(a,m,sigma)
        return q,'overlay',dict(**linfo,**ninfo,input='linear luminance',
                                method='Druckmüller (2013), ApJS 207, 25: eq. 11–14 (the equalized image E, as printed)',
                                display='E itself, in [0, 1]; the paper blends (1 - w)·gamma + w·E with w ≈ 0.2; in '
                                        'Overlay the layer opacity plays a role like w')
    elif name=='wow':
        residual,info=radial_log_residual(a,m,geometry)
        q,winfo=wow_measured(residual,m,geometry)
        if _raw: return q,'overlay',dict(kind='signed detail',**info,**winfo)
        rs=geometry.rsun_map()
        q,display=display_detail(q,m,scale_region=(rs>=1.1)&(rs<2.))
        if display['scale_region']=='given': display['display_scale_rsun']=[1.1,2.]
        return q,'overlay',dict(**info,**winfo,n_scales=6,noise_floor=3,**display)
    else:
        q=wow_edge_aware(a,m)
        if _raw: return q,'overlay',dict(kind='signed detail',input='linear luminance',n_scales=8)
        rs=geometry.rsun_map()
        q,display=display_detail(q,m,scale_region=(rs>=1.1)&(rs<2.))
        if display['scale_region']=='given': display['display_scale_rsun']=[1.1,2.]
        return q,'overlay',dict(input='linear luminance',n_scales=8,range_weights='guided (issue #4)',pairs='symmetric observed',
                                completeness=[.6,.995],level_sigma_px='min(150, max(32, 4*2^j))',**display)
    if _raw: return np.where(m,q,np.nan).astype(np.float32),'overlay',dict(kind='signed detail',**info)
    if achf_display=='rings':
        q,display=display_detail_rings(q,m,geometry)
    else:
        q,display=display_detail(q,m)
    return q,'overlay',dict(**info,**display)


def structure_filter(name, luminance, valid, geometry, *, edges='unbiased', _raw=False):
    """The layers of :data:`STRUCTURE` (since 1.4.1): (display layer in [0,1], 'overlay', effective parameters).

    All start from the residual of ln L about its smooth radial profile (:func:`radial_log_residual`), as the
    isotropic ACHF does, and end with the display per ring of :func:`display_detail_rings`.

    - ``hessian_ridge``: the ACHF iso 04 detail times the Frangi weight of curvilinear structure
      (:func:`ael.filters.ridge_weight`): rays, loops and cavity edges at any angle stay, isotropic grain is lowered.
    - ``steerable_g2``: the second derivative steered across the local structure (:func:`ael.filters.steerable_g2`),
      σ 1.5–12 px: filaments in any orientation, not only along r or θ.
    - ``mmt``: the residual minus its median background at the fifth scale of the pyramidal median transform
      (:func:`ael.filters.multiscale_median`), all five scales weighed alike (ACHF iso 04 favours the fine ones):
      no dark ring around a star, a prominence or the edge of the data.
    - ``noise_gate``: ACHF iso 04 of the residual after Fourier noise gating in (ln r, PA) (:func:`ael.filters.noise_gate`).
    - ``coherence_diffusion``: the 8–32 px band of the residual after coherence-enhancing diffusion
      (:func:`ael.filters.coherence_diffusion`), computed on a copy reduced to at most 6 Mpx. ⚠ On pure noise the
      diffusion draws strokes; judge it with a null control.

    ``edges`` (since 1.5.0) acts on ``hessian_ridge`` only: with ``'unbiased'`` its radial profile is measured in
    chain and its means are local fits of order 2, as in the isotropic ACHF. The other four keep the 1.4.2 operators
    (they have not been through the false-hole gate).
    """
    if edges not in EDGES: raise ValueError(f'edges must be one of {EDGES}')
    cured=edges=='unbiased' and name=='hessian_ridge'; mean=_smoother('unbiased' if cured else 'classic')
    if name not in STRUCTURE: raise ValueError(f'{name!r} is not one of {STRUCTURE}')
    a=np.asarray(luminance,np.float32)
    m=valid & np.isfinite(a) & (a>0)
    if not m.any(): raise ValueError('no positive observed luminance')
    residual,info=radial_log_residual(a,m,geometry,partial_annuli='chain' if cured else 'observed')
    m=np.isfinite(residual)
    sigmas,outer=ISO['achf_iso_04']

    def iso_bands(field):
        ok=np.isfinite(field)
        detail=np.zeros(field.shape,np.float32)
        for s in sigmas:
            detail+=(field-mean(field,ok,s,min_support=.01))/len(sigmas)
        return mean(detail,ok,outer,min_support=.01)

    if name=='hessian_ridge':
        weight,winfo=F.ridge_weight(residual,m,fit_order=2 if cured else 0)
        q=iso_bands(residual)*weight
        info.update(detail='ACHF iso 04 (σ 1–16 px, outer 1.5 px)',ridge_weight=winfo,
                    ridge_weight_median=float(np.nanmedian(weight[m])))
    elif name=='steerable_g2':
        sig=(1.5,3.0,6.0,12.0)
        q=F.steerable_g2(residual,m,sigmas=sig,integration=2.0)
        info.update(method='−σ²·G2 steered across the structure tensor (Freeman & Adelson 1991)',sigmas_px=list(sig),
                    integration='2σ')
    elif name=='mmt':
        planes=F.multiscale_median(residual,m,n_scales=5)
        q=np.zeros(residual.shape,np.float32)
        for plane in planes: q+=np.where(np.isfinite(plane),plane,0)/len(planes)
        q=F.normalized_gaussian(np.where(m,q,np.nan),m,outer,min_support=.01)
        info.update(method='pyramidal median transform (Starck, Murtagh & Bijaoui 1998), 5×5 medians of observed pixels',
                    scales_px=[1,2,4,8,16],outer_sigma_px=outer)
    elif name=='noise_gate':
        gated,ginfo=F.noise_gate(residual,m,geometry)
        q=iso_bands(gated)
        info.update(detail='ACHF iso 04 (σ 1–16 px, outer 1.5 px) of the gated residual',noise_gate=ginfo)
    else:
        f=max(1,int(np.ceil(np.sqrt(residual.size/6e6))))
        small=residual
        if f>1:
            # padded with no data to a multiple of f, so the reduced copy is enlarged back where it came from (1.4.1)
            padded=F._pad_to(residual,f)
            small=F._block_mean(padded,f)
        diffused,dinfo=F.coherence_diffusion(small,np.isfinite(small))
        ok=np.isfinite(diffused)
        band=F.normalized_gaussian(diffused,ok,8/f,min_support=.01)-F.normalized_gaussian(diffused,ok,32/f,min_support=.01)
        q=F._up(band,padded.shape)[:residual.shape[0],:residual.shape[1]] if f>1 else band
        info.update(coherence_diffusion=dinfo,reduction=f,band_px=[8,32])
    q=np.where(m,q,np.nan).astype(np.float32)
    if _raw: return q,'overlay',dict(kind='signed detail',**info)
    q,display=display_detail_rings(q,m,geometry)
    return q,'overlay',dict(**info,**display)


def filter_detail(name, luminance, valid, geometry, *, upsilon_curve=None, edges='unbiased'):
    """A layer **before its display mapping** (since 1.5.0): ``(values, blend mode, info)``.

    :func:`make_filter` ends every layer with a display step measured on the layer itself (one robust spread, or a
    level and a spread per ring). That is right for one image, and wrong as soon as two layers must be shown with the
    *same* yardstick — a layer of a noise-reduced base next to the layer of the plain base, two half-stacks, two optics:
    a yardstick measured ring by ring on one of them carries the noise of its own estimate, and applied to a cleaner
    layer it is printed as fine concentric rings ("gramophone grooves"; measured on the 2026 image: coherence between
    sectors 0.76–0.92, against −0.07 for the layer shown with its own yardstick). With this function the operator and
    the display are two steps: take the detail here, measure the yardstick once on the observed data
    (:func:`frozen_display`), keep it, and apply it to every layer that must be compared.

    ``values`` is the signed detail (NRGF in units of the ring spread, ACHF, WOW, the structure layers), the rank in
    [0, 1] (RHEF, with ``upsilon_curve`` if given) or the MGN output before its limits; NaN where there is no data.
    NAFE, SWAP and Larson–Sekanina have no separate display step and are refused."""
    return make_filter(name, luminance, valid, geometry, upsilon_curve=upsilon_curve, edges=edges, _raw=True)


def frozen_display(reference, valid, *, target=None, knots=257, region=None):
    """A display curve measured once and kept (since 1.5.0): returns ``(apply, info)``.

    Without ``target``: the curve of :func:`display_detail`, ``0.5 + 0.5·tanh(x / (2.5·spread))``, with the spread
    (1.4826·MAD) of ``reference`` over ``valid`` (and ``region``) — one number for the whole layer, no ring statistics.

    With ``target`` (a display layer in [0, 1] on the same grid, for example the layer an image already has): the
    monotone curve that gives ``reference`` the distribution of ``target`` over the pixels where both are observed
    (quantile matching at ``knots`` quantiles, linear in between, the end values beyond). It reproduces black and
    white points and any curve the old layer had, with no fit per ring or per sector.

    ``apply(x)`` maps any detail on that grid or another (a second layer, a half-stack) with the *same* curve; NaN stays NaN."""
    ref = np.asarray(reference, np.float32)
    good = np.asarray(valid, bool) & np.isfinite(ref)
    if region is not None:
        region = np.asarray(region, bool)
        if (good & region).sum() >= 1000: good = good & region
    if good.sum() < 1000: raise ValueError('frozen_display needs at least 1000 observed pixels')
    if target is None:
        median = float(np.median(ref[good]))
        scale = max(float(1.4826 * np.median(np.abs(ref[good] - median))), 1e-12)

        def apply(x):
            x = np.asarray(x, np.float32)
            return np.where(np.isfinite(x), .5 + .5 * np.tanh(x / np.float32(2.5 * scale)), np.nan).astype(np.float32)
        return apply, dict(curve='0.5 + 0.5·tanh(x / (2.5·spread))', spread=scale, pixels=int(good.sum()))
    tgt = np.asarray(target, np.float32)
    both = good & np.isfinite(tgt)
    if both.sum() < 1000: raise ValueError('frozen_display needs at least 1000 pixels observed in both layers')
    qs = np.linspace(0, 1, int(knots))
    xr = np.quantile(ref[both].astype(np.float64), qs); yt = np.quantile(tgt[both].astype(np.float64), qs)
    keep = np.r_[True, np.diff(xr) > 0]                      # strictly increasing abscissae for the interpolation
    xr, yt = xr[keep], yt[keep]
    if len(xr) < 2: raise ValueError('the reference layer is constant: no curve to measure')

    def apply(x):
        x = np.asarray(x, np.float32)
        return np.where(np.isfinite(x), np.interp(x, xr, yt), np.nan).astype(np.float32)
    rho = float(np.corrcoef(ref[both][::max(1, both.sum() // 2_000_000)], tgt[both][::max(1, both.sum() // 2_000_000)])[0, 1])
    return apply, dict(curve='quantile matching to a target layer', knots=int(len(xr)), pixels=int(both.sum()),
                       x=[float(v) for v in xr], y=[float(v) for v in yt], correlation_with_target=rho)
