"""
Bead size, shape and drying time-course from time-lapse photos of hydrogel beads in a dish.
Beads are outlined by Cellpose (Cellpose-SAM, model "cpsam_v2"); everything else is measured
from those outlines.

Per photo (sorted by EXIF capture time):
  1. Finds the dish rim and the reference coin (Hough circle + sub-pixel edge fit); px -> mm
     from the coin measured in each photo (or from DISH_DIAMETER_MM if chosen).
     Times are in hours from the first photo.
  2. Cellpose outlines every bead (works for packed, separated and dried beads).
  3. Objects reaching the outer RIM_EXCLUDE zone are dropped (rim reflections, marker
     writing, beads distorted by the curved wall).
  4. For each bead: equivalent diameter, area, Feret max/min, ellipse axes, aspect ratio,
     circularity, solidity, whether it touches a neighbour, and whether it has dried
     (yellow compared with the floor right around it).
  5. Beads are linked photo to photo (tracking); a bead whose size suddenly jumps
     (segmentation glitch) is flagged and left out of the summary statistics.

STEP 1 of 3. Steps 2 (bead_size_tables.py) and 3 (origin_bead_size_plots.py, in Origin) read
its bead_analysis.xlsx. Give one sample's folder name (or path); without it, every sample
folder in INPUT_FOLDER is analysed, one after another.

Outputs, in OUTPUT_FOLDER\\<sample>_analysis:
  bead_analysis.xlsx      Summary (per photo), All beads, Drying time per bead,
                          Failed photos (if any), Settings
  drying_map.png          left: drying time of each bead painted on one real photo of the dish;
                          right: drying time vs distance from the dish centre (ring medians,
                          Spearman rho)
  timelapse.gif           all outline images as an animation
  overlays/               every photo with outlines - LOOK AT THESE
                          red = wet bead, cyan = dried bead, orange = outer rim band and
                          magenta = sudden size jump (both seen but not measured)
  masks/                  Cellpose masks (re-used on the next run, so changing filters or
                          plots does not need Cellpose again; delete to force a re-run)

Setup (once, Anaconda Prompt):
  conda create -n beads python=3.11 -y
  conda activate beads
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
  pip install cellpose opencv-python scikit-image scipy pandas openpyxl matplotlib pillow
Run (Command Prompt, in the folder that holds this script):
  "<path to python.exe>" bead_drying_cellpose.py                    -> every sample in INPUT_FOLDER
  "<path to python.exe>" bead_drying_cellpose.py "<sample>"         -> only that one sample
"""

# ----------------------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------------------
INPUT_FOLDER = r"C:\Users\pelinn\Desktop\image analysis\samples"   # one subfolder per sample
MODEL = "cpsam_v2"            # Cellpose model name (downloaded once into Cellpose's cache)
                              # or the full path to a model file (e.g. one you retrained)
CELLPOSE_SCALE = 0.4          # photo is shrunk by this factor before Cellpose (tested: 0.4)
CELLPOSE_FLOW_THRESHOLD = 0.4     # Cellpose defaults. Tested on IMG_0182 (2 % alg): more
CELLPOSE_CELLPROB_THRESHOLD = 0.0 # permissive values found a few missed beads but drew all
                                  # outlines 9-19 % larger in area, so the defaults are kept
SAMPLE_SETTINGS = {           # settings that differ for ONE sample (folder name -> settings);
                              # every other sample keeps the values in this list. Use it for a
                              # batch whose beads dry into irregular flakes, e.g.
                              # "2_alg+0.2M NO3": {"CELLPOSE_SCALE": 0.6,
                              #                    "CELLPOSE_CELLPROB_THRESHOLD": -2.0},
                              # choose the values with cellpose_settings_test.py first.
    # 29 Dec: setting I of the settings test (215 instead of 73 beads found at 41 h;
    # outlines of round beads ~7 % larger in diameter than with the defaults)
    "2_alg+0.2M NO3": {"CELLPOSE_SCALE": 0.3, "CELLPOSE_FLOW_THRESHOLD": 0.8,
                       "CELLPOSE_CELLPROB_THRESHOLD": -2.0},
    # 29 Dec: setting J (212 instead of 62 beads found at 40 h; outlines ~9 % larger in
    # diameter than with the defaults; setting I found only 165 here)
    "2.5_ alg+0.2M NO3": {"CELLPOSE_SCALE": 0.3, "CELLPOSE_FLOW_THRESHOLD": 1.0,
                          "CELLPOSE_CELLPROB_THRESHOLD": -3.0},
}
DISH_DIAMETER_MM = 90.0       # only used when SCALE_REFERENCE = "dish": diameter of the rim
                              # circle found (yellow circle on the overlays)
RIM_EXCLUDE = 0.96            # drop objects whose outline reaches beyond this fraction of
                              # the dish radius
DRIED_YELLOW_DELTA = 6.0      # bead is "dried" when its b* (yellowness, CIE Lab) exceeds
                              # the floor around it by this much (wet gel is bluer: < 0)
TRACK_JUMP = (0.80, 1.25)     # area / bead's own running median outside this -> flagged
TRACK_MAX_GAP = 3             # a bead missed in up to this many photos in a row keeps its track
TURN_CHECK_MM = 0.3           # if beads sit this far (median) from where they were in the photo
                              # before, the dish was probably turned: its rotation is measured and
                              # tracking follows it (see link_tracks); the photo gets a check note
OVERLAY_COLOURS = {           # outline colours on the overlays and the GIF, as (B, G, R)
    "wet": (0, 0, 255),       # red: measured, wet
    "dried": (255, 255, 0),   # cyan: measured, dried (yellow)
    "rim": (0, 140, 255),     # orange: in the outer band (beyond RIM_EXCLUDE), not measured;
                              #   the thin orange circle is the RIM_EXCLUDE line
    "jump": (255, 0, 255),    # magenta: sudden size jump (segmentation glitch), not measured
}
DRYING_MAP_TIME_H = None      # drying_map.png: photo nearest this time (h);
                              # None = the last photo before the first bead turns yellow
                              # (beads still full-size and white, nearly all of them tracked)
COLOUR_RANGE_PERCENTILES = (2, 98)  # drying-time colour scale (map, and in step 2 the lines):
                              # stretched over these percentiles of the drying times, so one
                              # odd bead cannot squeeze everyone else into a few colours; the
                              # few beads outside get the end colour. (0, 100) = min to max
DRYING_MAP_ALPHA = 0.65       # how strongly the colour covers each bead (0 = invisible, 1 = solid)
USE_GPU = True
OUTPUT_FOLDER = r"C:\Users\pelinn\Desktop\image analysis\results"
                              # None -> "<sample folder>_analysis" next to each sample;
                              # or a folder in which "<sample>_analysis" folders are made
SCALE_REFERENCE = "coin"      # "dish": px -> mm from DISH_DIAMETER_MM (rim circle);
                              # "coin": from a round coin lying next to the dish
COIN_BORROW_MAX_RIM_CHANGE = 0.02   # see calibration: a photo whose coin is misdetected borrows
                                    # the coin of the nearest good photo, unless the dish rim
                                    # changed more than this (2 %) since then -> photo dropped
COIN_DIAMETER_MM = 28.0       # needed for "coin" (5 TL coin: 28 mm); the coin
                              # lies on the table, close to the plane of the beads
MAKE_GIF = True               # time-lapse GIF of the outline images
GIF_WIDTH = 640               # px; larger = sharper but bigger file
GIF_FRAME_MS = 250            # time per photo in the GIF
# ----------------------------------------------------------------------------

import math
import os
import sys
from datetime import datetime

import cv2
import numpy as np
import pandas as pd
from scipy import ndimage as ndi
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree
from skimage.measure import regionprops

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff")
_model = None


# ============================================================================
# helpers
# ============================================================================
def capture_time(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            ex = im.getexif()
            sub = ex.get_ifd(0x8769)
        for tag in (36867, 36868, 306):
            raw = sub.get(tag) or ex.get(tag)
            if raw:
                return datetime.strptime(str(raw).strip()[:19], "%Y:%m:%d %H:%M:%S"), "EXIF"
    except Exception:
        pass
    return datetime.fromtimestamp(os.path.getmtime(path)), "file modified time (CHECK)"


def find_dish(gray, r_hint=None):
    """Dish rim by Hough circle on a 4x-shrunk photo. With r_hint (px), only radii within
    +-3 % of it are accepted: the dish wall has an inner and an outer edge, and an
    unconstrained search sometimes locks onto the inner one (~5 % smaller)."""
    s = 4
    small = cv2.GaussianBlur(cv2.resize(gray, None, fx=1 / s, fy=1 / s), (9, 9), 2)
    h, w = small.shape
    if r_hint:
        lo, hi = int(r_hint * 0.97 / s), int(r_hint * 1.03 / s) + 1
    else:
        lo, hi = int(min(h, w) * 0.25), int(min(h, w) * 0.55)
    c = cv2.HoughCircles(small, cv2.HOUGH_GRADIENT, dp=1, minDist=w, param1=60, param2=30,
                         minRadius=lo, maxRadius=hi)
    if c is None:
        return None
    x, y, r = c[0][0] * s
    return int(x), int(y), int(r)


def locate_dishes(paths):
    """Dish rim in every photo of a sample, in three steps:
    1. rough Hough search in every photo; the median radius is the expected rim size;
    2. search again within +-3 % of that size (the wall has an inner and an outer edge,
       and the rough search sometimes takes the inner one), then sub-pixel fit of the rim
       with refine_circle (edge searched only within +-3 % of the radius);
    3. a photo whose rim is still more than 1 % off the median is fitted again starting
       from the nearest photo with a good rim, and the fit closer to the median is kept.
    Returns one (x, y, r) in whole pixels per photo, or None where nothing was found."""
    grays = lambda p: cv2.imread(p, cv2.IMREAD_GRAYSCALE)
    rough = [find_dish(grays(p)) for p in paths]
    rs = [d[2] for d in rough if d]
    if not rs:
        return [None] * len(paths)
    r_med = float(np.median(rs))
    fits = []
    for p in paths:
        g = grays(p)
        d = find_dish(g, r_med)
        f = refine_circle(g, *d, band=0.03) if d else None
        fits.append(f if f else d)
    off = lambda f: abs(f[2] / r_med - 1) if f else 1.0
    good = [i for i, f in enumerate(fits) if off(f) <= 0.01]
    for i, f in enumerate(fits):
        if off(f) <= 0.01 or not good:
            continue
        j = min(good, key=lambda g_: abs(g_ - i))
        f2 = refine_circle(grays(paths[i]), *fits[j], band=0.03)
        if f2 and off(f2) < off(f):
            fits[i] = f2
    return [tuple(int(round(v)) for v in f) if f else None for f in fits]


def find_coin(gray, dish):
    """Largest clear circle outside the dish (a reference coin); diameter in px or None."""
    x, y, r = dish
    s = 2
    g = gray.copy()
    cv2.circle(g, (x, y), int(r * 1.05), 0, -1)              # hide the dish
    small = cv2.GaussianBlur(cv2.resize(g, None, fx=1 / s, fy=1 / s), (7, 7), 1.5)
    c = cv2.HoughCircles(small, cv2.HOUGH_GRADIENT, dp=1, minDist=r / s, param1=80, param2=40,
                         minRadius=int(0.15 * r / s), maxRadius=int(0.7 * r / s))
    if c is None:
        return None
    cs = [cc for cc in c[0] if math.hypot(cc[0] * s - x, cc[1] * s - y) > r + cc[2] * s]
    if not cs:
        return None
    cx, cy, cr = (float(v) * s for v in max(cs, key=lambda cc: cc[2]))
    fit = refine_circle(gray, cx, cy, cr)
    return 2 * fit[2] if fit else 2 * cr


def refine_circle(gray, cx, cy, r, n_rays=360, band=0.08):
    """Sub-pixel circle fit: along rays from the rough centre, find the strongest edge
    within +-band*r of the rough radius, then least-squares fit a circle to those edge
    points, dropping outliers (glare, a finger, the coin's inner ring) twice."""
    g = cv2.GaussianBlur(gray, (0, 0), 1.5).astype(np.float32)
    ang = np.linspace(0, 2 * np.pi, n_rays, endpoint=False)
    rr = np.arange(r * (1 - band), r * (1 + band), 0.5)
    xs = (cx + np.outer(np.cos(ang), rr)).astype(np.float32)
    ys = (cy + np.outer(np.sin(ang), rr)).astype(np.float32)
    prof = cv2.remap(g, xs, ys, cv2.INTER_LINEAR, borderValue=0)
    grad = np.abs(np.diff(prof, axis=1))
    k = np.argmax(grad, axis=1)
    ok = grad[np.arange(n_rays), k] > 0.3 * np.median(grad.max(axis=1))
    rad = rr[k] + 0.25                                  # edge between two samples
    px, py = cx + rad * np.cos(ang), cy + rad * np.sin(ang)
    px, py = px[ok], py[ok]
    for _ in range(3):
        if len(px) < 30:
            return None
        A = np.c_[2 * px, 2 * py, np.ones_like(px)]     # x^2+y^2 = 2ax + 2by + c
        sol, *_ = np.linalg.lstsq(A, px ** 2 + py ** 2, rcond=None)
        a, b, cc = sol
        R = math.sqrt(cc + a * a + b * b)
        res = np.abs(np.hypot(px - a, py - b) - R)
        keep = res < max(2.5 * np.median(res), 1.0)
        px, py = px[keep], py[keep]
    return a, b, R


def get_model():
    global _model
    if _model is None:
        import torch
        from cellpose import models
        gpu = USE_GPU and torch.cuda.is_available()
        if USE_GPU and not gpu:
            print("WARNING: no GPU found by PyTorch - Cellpose will be slow.")
        _model = models.CellposeModel(gpu=gpu, pretrained_model=MODEL)
    return _model


def cellpose_masks(small_bgr, cache_path):
    """Cellpose outlines, cached. The cache file name records the crop (dish position and
    size) and the Cellpose settings, so a cached mask is only reused for exactly the same
    input; anything else (new dish detection, other thresholds) is outlined again."""
    if cache_path and os.path.exists(cache_path):
        m = np.load(cache_path).astype(np.int32)
        if m.shape == small_bgr.shape[:2]:
            return m
    masks, _, _ = get_model().eval(small_bgr[:, :, ::-1], batch_size=8,
                                   flow_threshold=CELLPOSE_FLOW_THRESHOLD,
                                   cellprob_threshold=CELLPOSE_CELLPROB_THRESHOLD)
    if cache_path:
        np.save(cache_path, masks.astype(np.uint16))
    return masks.astype(np.int32)


def min_caliper(coords):
    hull = cv2.convexHull(coords[:, ::-1].astype(np.float32)).reshape(-1, 2)
    if len(hull) < 3:
        return 0.0
    best = np.inf
    for i in range(len(hull)):
        p, q = hull[i], hull[(i + 1) % len(hull)]
        e = q - p
        n = math.hypot(*e)
        if n < 1e-9:
            continue
        v = hull - p
        best = min(best, np.abs(e[0] * v[:, 1] - e[1] * v[:, 0]).max() / n)
    return float(best)


# ============================================================================
# one photo
# ============================================================================
def analyse_photo(path, mask_dir, dish):
    img = cv2.imread(path)
    if img is None:
        raise IOError("cannot read image")
    if dish is None:
        raise RuntimeError("dish rim not found")
    x, y, r = dish
    ox, oy = max(0, x - r), max(0, y - r)          # top-left corner of the crop
    crop = img[oy:y + r, ox:x + r]
    sc = CELLPOSE_SCALE
    small = cv2.resize(crop, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    stem = os.path.splitext(os.path.basename(path))[0]
    key = (f"{stem}_scale{sc}_dish{x}-{y}-{r}"
           f"_ft{CELLPOSE_FLOW_THRESHOLD}_cp{CELLPOSE_CELLPROB_THRESHOLD}_masks.npy")
    masks = cellpose_masks(small, os.path.join(mask_dir, key))

    cy, cx = (y - oy) * sc, (x - ox) * sc           # dish centre in the small image
    R = r * sc
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    bstar = lab[..., 2] - 128
    any_bead = masks > 0
    grown = ndi.grey_dilation(masks, size=5)        # for "touching" test

    beads = []
    for rp in regionprops(masks):
        i = rp.label
        sl = rp.slice
        m = masks[sl] == i
        cyb, cxb = rp.centroid
        eqd = 2 * math.sqrt(rp.area / math.pi)
        excluded = math.hypot(cxb - cx, cyb - cy) + eqd / 2 > RIM_EXCLUDE * R
        # local floor yellowness: ring 3-10 px around the bead, other beads excluded
        pad = 12
        ys = slice(max(0, sl[0].start - pad), sl[0].stop + pad)
        xs = slice(max(0, sl[1].start - pad), sl[1].stop + pad)
        mm_ = masks[ys, xs] == i
        ring = ndi.binary_dilation(mm_, iterations=10) & ~ndi.binary_dilation(mm_, iterations=3) \
            & ~any_bead[ys, xs]
        floor_b = float(np.median(bstar[ys, xs][ring])) if ring.sum() > 20 else np.nan
        bead_b = float(np.median(bstar[sl][m]))
        delta_b = bead_b - floor_b
        nb = grown[sl][ndi.binary_dilation(m, iterations=2)]
        touching = bool(((nb != i) & (nb > 0)).any())
        maj, mnr = rp.axis_major_length, max(rp.axis_minor_length, 1e-6)
        per = rp.perimeter_crofton
        k = 1 / sc                       # small-image px -> full-photo px; mm at calibration
        beads.append(dict(
            label=i, x_px=ox + cxb / sc, y_px=oy + cyb / sc,
            x_rel_mm=(cxb - cx) * k, y_rel_mm=(cyb - cy) * k,
            eq_diameter_mm=eqd * k, area_mm2=rp.area * k * k,
            feret_max_mm=rp.feret_diameter_max * k, feret_min_mm=min_caliper(rp.coords) * k,
            major_axis_mm=maj * k, minor_axis_mm=mnr * k,
            aspect_ratio=maj / mnr,
            circularity=min(1.0, 4 * math.pi * rp.area / per ** 2) if per > 0 else np.nan,
            solidity=rp.solidity,
            yellowness_vs_floor=delta_b,
            dried=bool(delta_b > DRIED_YELLOW_DELTA) if not np.isnan(delta_b) else False,
            touching_neighbour=touching,
            rim_excluded=excluded,
            size_px_in_cellpose_image=eqd))
    coin_px = find_coin(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), dish) \
        if SCALE_REFERENCE == "coin" else None
    # the full photo is not kept (about 55 MB each); draw_overlay reads it again
    return dict(path=path, masks=masks, beads=beads, dish=dish,
                crop_origin=(ox, oy), coin_px=coin_px)


def outline(res, label):
    """Outline of one bead (Cellpose mask) in full-photo pixel coordinates."""
    m = (res["masks"] == label).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    o = np.array(res["crop_origin"], np.float32)
    return [(c.astype(np.float32) / CELLPOSE_SCALE + o).astype(np.int32) for c in cs]


def draw_overlay(res, lines, flagged_labels=()):
    img = cv2.imread(res["path"])
    lw = max(2, int(img.shape[1] / 1500))
    for b in res["beads"]:
        cs = outline(res, b["label"])
        if b["rim_excluded"]:                      # outer band: seen, but not measured
            col, w = OVERLAY_COLOURS["rim"], lw
        elif b["label"] in flagged_labels:         # sudden size jump: not measured
            col, w = OVERLAY_COLOURS["jump"], lw
        elif b["dried"]:
            col, w = OVERLAY_COLOURS["dried"], lw
        else:
            col, w = OVERLAY_COLOURS["wet"], lw
        cv2.polylines(img, cs, True, col, w, cv2.LINE_AA)
    x, y, r = res["dish"]
    cv2.circle(img, (x, y), r, (0, 255, 255), lw)
    cv2.circle(img, (x, y), int(r * RIM_EXCLUDE), OVERLAY_COLOURS["rim"], max(1, lw // 2))
    s = img.shape[1] / 1400
    for k, t in enumerate(lines):
        yy = int((40 + 38 * k) * s)
        cv2.putText(img, t, (15, yy), cv2.FONT_HERSHEY_SIMPLEX, s, (0, 0, 0), int(5 * s))
        cv2.putText(img, t, (15, yy), cv2.FONT_HERSHEY_SIMPLEX, s, (0, 255, 0), int(2 * s))
    # colour key, stacked down the left edge (free space beside the dish, inside the GIF crop),
    # each entry in its own outline colour
    key = [("wet", "wet"), ("dried", "dried"),
           (f"outer {100 - 100 * RIM_EXCLUDE:.0f} % band", "rim"), ("  (not measured)", "rim"),
           ("size jump", "jump"), ("  (not measured)", "jump")]
    for k, (t, c) in enumerate(key):
        yy = int((40 + 38 * (len(lines) + 1 + k)) * s)
        cv2.putText(img, t, (15, yy), cv2.FONT_HERSHEY_SIMPLEX, s, (0, 0, 0), int(5 * s))
        cv2.putText(img, t, (15, yy), cv2.FONT_HERSHEY_SIMPLEX, s, OVERLAY_COLOURS[c], int(2 * s))
    return cv2.resize(img, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


# ============================================================================
# tracking
# ============================================================================
def dish_turn(P, Q):
    """Rotation (about the dish centre) + small shift that best puts the bead centres P of the
    earlier photos onto the centres Q of this photo (both in mm from the dish centre).
    Returns (angle in degrees, shift, median distance before, after); angle 0 when the beads
    have not moved more than TURN_CHECK_MM or no rotation explains the move."""
    tree = cKDTree(Q)
    before = float(np.median(tree.query(P)[0]))
    if before <= TURN_CHECK_MM or len(P) < 10 or len(Q) < 10:
        return 0.0, np.zeros(2), before, before

    def fit(deg):
        t = np.radians(deg)
        X = P @ np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]).T
        sh = np.zeros(2)
        for _ in range(4):                                  # refine the shift
            d, i = tree.query(X + sh)
            ok = d < 2 * TURN_CHECK_MM + 1
            if ok.sum() > 10:
                sh += np.median((Q[i] - (X + sh))[ok], axis=0)
        return float(np.median(tree.query(X + sh)[0])), sh

    coarse = min(((fit(a)[0], a) for a in np.arange(-180, 180, 0.5)))
    best = min(((*fit(a), a) for a in np.arange(coarse[1] - 0.5, coarse[1] + 0.5, 0.05)),
               key=lambda r: r[0])
    if best[0] > 0.5 * before:                              # rotation does not explain it
        return 0.0, np.zeros(2), before, before
    return best[2], best[1], before, best[0]


def link_tracks(frames):
    """Hungarian matching of bead centres (mm from dish centre) between photos, allowed up to
    0.75 x the bead's diameter apart; a bead missed by Cellpose in up to TRACK_MAX_GAP photos
    in a row keeps its track. If the dish was turned between photos (beads far from where
    they were, but all in the same arrangement), the turn is measured and the earlier
    positions are turned with it before matching."""
    next_id, open_tracks = 1, {}
    for fi, fr in enumerate(frames):
        bl = [b for b in fr["beads"] if not b["rim_excluded"]]
        cand = [(t, v) for t, v in open_tracks.items() if fi - v[0] <= TRACK_MAX_GAP + 1]
        fr["turn_deg"] = 0.0
        if bl and cand:
            P = np.array([[v[1], v[2]] for _, v in cand])
            Q = np.array([[b["x_rel_mm"], b["y_rel_mm"]] for b in bl])
            deg, sh, before, after = dish_turn(P, Q)
            if deg:
                t = np.radians(deg)
                R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
                for tid, v in list(open_tracks.items()):
                    x, y = R @ np.array([v[1], v[2]]) + sh
                    open_tracks[tid] = (v[0], x, y, v[3])
                cand = [(t_, open_tracks[t_]) for t_, _ in cand]
                fr["turn_deg"] = deg
                print(f"  {fr['item']['file']}: dish turned {deg:+.1f} deg since the photo before "
                      f"(beads {before:.2f} mm off, {after:.2f} mm after turning) - tracks follow it")
            P = np.array([[v[1], v[2]] for _, v in cand])
            Q = np.array([[b["x_rel_mm"], b["y_rel_mm"]] for b in bl])
            gate = np.array([0.75 * v[3] for _, v in cand])[:, None]
            D = np.hypot(P[:, None, 0] - Q[None, :, 0], P[:, None, 1] - Q[None, :, 1])
            cost = np.where(D <= gate, D, 1e9)
            ri, ci = linear_sum_assignment(cost)
            for i, j in zip(ri, ci):
                if cost[i, j] < 1e9:
                    bl[j]["track_id"] = cand[i][0]
        for b in bl:
            if "track_id" not in b:
                b["track_id"] = next_id
                next_id += 1
            open_tracks[b["track_id"]] = (fi, b["x_rel_mm"], b["y_rel_mm"], b["eq_diameter_mm"])


# ============================================================================
# one sample folder
# ============================================================================
def analyse_sample(folder):
    name = os.path.basename(folder.rstrip("\\/"))
    out = (os.path.join(OUTPUT_FOLDER, name + "_analysis") if OUTPUT_FOLDER
           else folder.rstrip("\\/") + "_analysis")
    ov_dir = os.path.join(out, "overlays")
    mask_dir = os.path.join(out, "masks")       # Cellpose outlines, reused on the next run
    os.makedirs(ov_dir, exist_ok=True)
    os.makedirs(mask_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXT))
    items = []
    for f in files:
        t, src = capture_time(os.path.join(folder, f))
        items.append(dict(file=f, path=os.path.join(folder, f), time=t, time_source=src))
    items.sort(key=lambda d: d["time"])
    if not items:
        print(f"{name}: no images"); return None
    t0, tcol = items[0]["time"], "elapsed_h"
    print(f"\n=== {name}: {len(items)} photos ===")

    dishes = locate_dishes([it["path"] for it in items])

    frames, failed = [], []
    for k, it in enumerate(items, 1):
        el = (it["time"] - t0).total_seconds() / 3600
        try:
            res = analyse_photo(it["path"], mask_dir, dishes[k - 1])
        except Exception as e:
            print(f"[{k}/{len(items)}] {it['file']}: FAILED ({e})")
            failed.append(dict(file=it["file"], time=it["time"], error=str(e)))
            continue
        res.update(item=it, elapsed=el)
        frames.append(res)
        ok = [b for b in res["beads"] if not b["rim_excluded"]]
        print(f"[{k}/{len(items)}] {it['file']}  t={el:6.2f} h  beads={len(ok):4d}  "
              f"dried={sum(b['dried'] for b in ok)}", flush=True)
    if not frames:
        return None

    # calibration (px -> mm). Bead lengths were written in full-photo pixels; here each photo
    # gets its mm per pixel and all its lengths are multiplied by it.
    #   coin: each photo is scaled by the coin measured IN THAT PHOTO, so a camera, zoom or
    #         coin change between photos is followed. The rim is used only to CHECK the coin:
    #         a zoom change alters both by the same factor, while a misdetected coin (e.g. the
    #         inner disc of the bimetal 5 TL coin, ~2/3 of its diameter) changes only the coin.
    #         When coin/rim differs by >2 % from the series median ratio, or no coin is found,
    #         the photo takes the coin size measured in the nearest earlier photo with a good
    #         coin (the next one if there is none before). If the dish rim has changed by more
    #         than COIN_BORROW_MAX_RIM_CHANGE since that photo (camera moved, so the borrowed
    #         coin would no longer fit), the photo is dropped from the analysis instead.
    #   dish: one scale per series from the median rim size (the rim jitters ~1 %).
    r_med = float(np.median([fr["dish"][2] for fr in frames]))
    coin_med = None
    if SCALE_REFERENCE == "coin":
        coins = [fr["coin_px"] for fr in frames if fr.get("coin_px")]
        if not COIN_DIAMETER_MM or not coins:
            sys.exit("SCALE_REFERENCE = 'coin' needs COIN_DIAMETER_MM and a coin in the photos.")
        ratio_med = float(np.median([fr["coin_px"] / fr["dish"][2] for fr in frames
                                     if fr.get("coin_px")]))
        for fr in frames:
            c = fr.get("coin_px")
            fr["coin_bad"] = (not c) or abs(c / fr["dish"][2] / ratio_med - 1) > 0.02
            fr["coin_used_px"] = c
        dropped = []
        for i, fr in enumerate(frames):
            if not fr["coin_bad"]:
                continue
            donors = ([frames[j] for j in range(i - 1, -1, -1) if not frames[j]["coin_bad"]]
                      + [frames[j] for j in range(i + 1, len(frames)) if not frames[j]["coin_bad"]])
            dn = donors[0] if donors else None
            if dn is None or abs(fr["dish"][2] / dn["dish"][2] - 1) > COIN_BORROW_MAX_RIM_CHANGE:
                dropped.append(fr)
                continue
            fr["coin_used_px"] = dn["coin_px"]
            fr["coin_from"] = dn["item"]["file"]
        for fr in dropped:
            print(f"  {fr['item']['file']}: coin not usable and the camera seems to have moved "
                  f"(dish rim changed) - photo DROPPED from the analysis")
            failed.append(dict(file=fr["item"]["file"], time=fr["item"]["time"],
                               error="coin misdetected or missing, and the dish rim changed by "
                                     f">{100 * COIN_BORROW_MAX_RIM_CHANGE:.0f} % since the last "
                                     "good coin - dropped"))
            stale = os.path.join(ov_dir, os.path.splitext(fr["item"]["file"])[0] + "_outlines.jpg")
            if os.path.exists(stale):              # an overlay from an earlier run would end up
                os.remove(stale)                   # in the GIF
        frames = [fr for fr in frames if fr not in dropped]
        if not frames:
            print(f"{name}: no photo left after the coin check"); return None
        good = [fr["coin_px"] for fr in frames if not fr["coin_bad"]]
        coin_med = float(np.median(good))
        cv_pct = 100 * float(np.std(good)) / coin_med
        n_bad = sum(fr["coin_bad"] for fr in frames)
        print(f"  coin measured in {len(good)}/{len(frames)} photos"
              f"{f' ({n_bad} took the coin of a neighbouring photo, see check column)' if n_bad else ''}"
              f"{f', {len(dropped)} dropped' if dropped else ''}: "
              f"median {coin_med:.1f} px (spread {cv_pct:.2f} % CV) = {COIN_DIAMETER_MM} mm; "
              f"dish rim = {2 * r_med * COIN_DIAMETER_MM / coin_med:.1f} mm")
    for fr in frames:
        f = (COIN_DIAMETER_MM / fr["coin_used_px"] if SCALE_REFERENCE == "coin"
             else DISH_DIAMETER_MM / (2 * r_med))
        fr["mm_per_px"] = f
        for b in fr["beads"]:
            for key in ("x_rel_mm", "y_rel_mm", "eq_diameter_mm", "feret_max_mm",
                        "feret_min_mm", "major_axis_mm", "minor_axis_mm"):
                b[key] *= f
            b["area_mm2"] *= f * f

    link_tracks(frames)
    rows = []
    for fr in frames:
        for b in fr["beads"]:
            rows.append({"sample": name, "file": fr["item"]["file"], "time": fr["item"]["time"],
                         tcol: fr["elapsed"], **b})
    beads = pd.DataFrame(rows)
    ok = beads[~beads.rim_excluded].copy()
    ok = ok.sort_values(["track_id", tcol])
    ok["track_length"] = ok.groupby("track_id")[tcol].transform("size")
    med = ok.groupby("track_id")["area_mm2"].transform(
        lambda s: s.rolling(5, center=True, min_periods=1).median())
    rat = ok.area_mm2 / med
    ok["size_jump_flag"] = (rat < TRACK_JUMP[0]) | (rat > TRACK_JUMP[1])
    beads = beads.merge(ok[["file", "label", "track_length", "size_jump_flag"]],
                        on=["file", "label"], how="left")
    beads["used_in_summary"] = (~beads.rim_excluded) & (beads.size_jump_flag == False)  # noqa

    n_med = np.median([(~pd.DataFrame(fr["beads"]).rim_excluded).sum() for fr in frames])
    srows = []
    for fr in frames:
        g = beads[beads.file == fr["item"]["file"]]
        u = g[g.used_in_summary]
        d = u.eq_diameter_mm
        flags = []
        if fr.get("turn_deg"):
            flags.append(f"dish turned {fr['turn_deg']:+.1f} deg since the photo before - "
                         "tracks followed the turn")
        if (~g.rim_excluded).sum() < 0.85 * n_med:
            flags.append("fewer beads than usual - check overlay")
        if abs(fr["dish"][2] - r_med) / r_med > 0.02:
            flags.append("dish rim found >2 % off - camera moved or rim misdetected, check")
        if SCALE_REFERENCE == "coin":
            if not fr.get("coin_px"):
                flags.append(f"coin not found - coin size taken from {fr['coin_from']}")
            elif fr["coin_bad"]:
                flags.append(f"coin misdetected ({fr['coin_px']:.0f} px) - coin size taken from "
                             f"{fr['coin_from']}")
            elif abs(fr["coin_px"] - coin_med) / coin_med > 0.02:
                flags.append("coin and dish both >2 % off the series median - zoom or "
                             "camera height changed; scale follows it")
        nb = (~g.rim_excluded).sum()
        if nb and (g.size_jump_flag == True).sum() / nb > 0.15:  # noqa
            flags.append(">15 % of beads jumped in size - check overlay")
        srows.append({
            "file": fr["item"]["file"], "time": fr["item"]["time"], tcol: fr["elapsed"],
            "time_source": fr["item"]["time_source"],
            "beads_in_dish": int((~g.rim_excluded).sum()), "beads_used": len(u),
            "pct_dried": 100 * u.dried.mean() if len(u) else np.nan,
            "median_eq_diameter_mm": d.median(),
            "p10_eq_diameter_mm": d.quantile(.10), "p25_eq_diameter_mm": d.quantile(.25),
            "p75_eq_diameter_mm": d.quantile(.75), "p90_eq_diameter_mm": d.quantile(.90),
            "mean_eq_diameter_mm": d.mean(), "sd_eq_diameter_mm": d.std(),
            "median_area_mm2": u.area_mm2.median(),
            "median_feret_max_mm": u.feret_max_mm.median(),
            "median_feret_min_mm": u.feret_min_mm.median(),
            "median_aspect_ratio": u.aspect_ratio.median(),
            "median_circularity": u.circularity.median(),
            "median_solidity": u.solidity.median(),
            "pct_touching": 100 * u.touching_neighbour.mean() if len(u) else np.nan,
            "mm_per_px": fr["mm_per_px"], "dish_radius_px": fr["dish"][2],
            "coin_diameter_px": fr.get("coin_px"),
            "coin_used_for_scale_px": fr.get("coin_used_px"),
            "check": "; ".join(flags)})
    summary = pd.DataFrame(srows)
    summary.insert(0, "sample", name)

    # overlays (after tracking, so size-jump beads can be drawn in their own colour)
    for fr in frames:
        g = beads[beads.file == fr["item"]["file"]]
        flagged = set(g.loc[g.size_jump_flag == True, "label"])  # noqa
        s = summary[summary.file == fr["item"]["file"]].iloc[0]
        lines = [f"{name} | {fr['item']['file']} | t = {fr['elapsed']:.2f} h",
                 f"beads {s.beads_used} used, dried {s.pct_dried:.0f} %",
                 f"median eq. d = {s.median_eq_diameter_mm:.2f} mm  "
                 f"AR = {s.median_aspect_ratio:.2f}  circ = {s.median_circularity:.2f}"]
        cv2.imwrite(os.path.join(ov_dir, os.path.splitext(fr["item"]["file"])[0] + "_outlines.jpg"),
                    draw_overlay(fr, lines, flagged), [cv2.IMWRITE_JPEG_QUALITY, 90])

    if MAKE_GIF:
        # GIF frames keep the text (top left) and the whole dish: crop to the dish's right and
        # bottom edge in the series (+4 % of its radius), in overlay pixels (half size)
        right = 0.5 * max(fr["dish"][0] + 1.04 * fr["dish"][2] for fr in frames)
        bottom = 0.5 * max(fr["dish"][1] + 1.04 * fr["dish"][2] for fr in frames)
        make_gif(ov_dir, os.path.join(out, "timelapse.gif"), (int(right), int(bottom)))
    # photos left out of the drying-time detection: only those whose DISH RIM was off (camera
    # moved / rim misdetected). A coin warning does not count: it changes only the mm scale.
    skip = set(summary.loc[summary.check.str.contains("dish rim found", na=False), "file"])
    drying = drying_times(beads, tcol, skip,
                          float(np.median([fr["mm_per_px"] * fr["dish"][2] for fr in frames])))
    if len(drying) >= 10:
        tc = "drying_time_h"
        if DRYING_MAP_TIME_H is None:      # last photo before the first bead turns yellow
            cand = [fr for fr in frames if fr["elapsed"] < drying[tc].min()] or frames[:1]
            fr_map = cand[-1]
        else:
            fr_map = min(frames, key=lambda fr: abs(fr["elapsed"] - DRYING_MAP_TIME_H))
        painted, n_col = paint_drying_map(fr_map, beads[beads.file == fr_map["item"]["file"]],
                                          drying)
        plot_drying_map(drying, painted, n_col, fr_map, os.path.join(out, "drying_map.png"), name)

    settings = {k: v for k, v in globals().items() if k.isupper() and k != "IMAGE_EXT"}
    settings.update({"sample folder": folder, "run at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                     "definitions": "eq. diameter = 2*sqrt(area/pi); aspect ratio = major/minor "
                                    "axis of fitted ellipse; circularity = 4*pi*area/perimeter^2; "
                                    "solidity = area/convex hull area; statistics exclude rim and "
                                    "size-jump beads; lengths in mm, times in h"})
    with pd.ExcelWriter(os.path.join(out, "bead_analysis.xlsx"), engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False)
        beads.drop(columns=["label"]).to_excel(xw, sheet_name="All beads", index=False)
        if len(drying):
            drying.to_excel(xw, sheet_name="Drying time per bead", index=False)
        if failed:
            pd.DataFrame(failed).to_excel(xw, sheet_name="Failed photos", index=False)
        pd.DataFrame(list(settings.items()), columns=["setting", "value"]).to_excel(
            xw, sheet_name="Settings", index=False)
    bad = summary[summary.check != ""]
    for _, r_ in bad.iterrows():
        print(f"  CHECK {r_.file}: {r_.check}")
    n0, n_end = summary.beads_used.iloc[:3].median(), summary.beads_used.iloc[-3:].median()
    if n_end < 0.7 * n0:
        print(f"  NOTE: only {n_end:.0f} of about {n0:.0f} beads are still found at the end. If the "
              "overlays show dried beads without an outline (irregular flakes), test Cellpose "
              "settings for this sample with cellpose_settings_test.py (see the manual).")
    print(f"  results: {out}")
    return summary


def make_gif(ov_dir, path, crop=None):
    """Animated GIF of the outline images (dish area, header text kept)."""
    from PIL import Image
    files = sorted(f for f in os.listdir(ov_dir) if f.endswith("_outlines.jpg"))
    if len(files) < 2:
        return
    frames = []
    for f in files:
        im = Image.open(os.path.join(ov_dir, f)).convert("RGB")
        w, h = im.size
        cw, ch = crop if crop else (int(w * 0.69), int(h * 0.8))
        im = im.crop((0, 0, min(w, cw), min(h, ch)))        # text + whole dish
        frames.append(im.resize((GIF_WIDTH, int(GIF_WIDTH * im.size[1] / im.size[0])), Image.LANCZOS))
    W, H = frames[0].size
    picks = sorted({0, len(frames) // 3, 2 * len(frames) // 3, len(frames) - 1})
    mosaic = Image.new("RGB", (W * len(picks), H))
    for k, i in enumerate(picks):
        mosaic.paste(frames[i], (k * W, 0))
    pal = mosaic.quantize(colors=160, method=Image.Quantize.MEDIANCUT)   # shared palette
    q = [fr.quantize(palette=pal, dither=Image.Dither.NONE) for fr in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=GIF_FRAME_MS, loop=0, optimize=True)


def drying_times(beads, tcol, skip_files, dish_radius_mm):
    """Per tracked bead: the first photo from which it stays dried (2 photos in a row),
    and where it was then. Beads already dried when first seen, or with a gap of more than
    one photo right before drying, are left out."""
    b = beads[beads.used_in_summary & ~beads.file.isin(skip_files)].sort_values(["track_id", tcol])
    rows = []
    for tid, g in b.groupby("track_id"):
        if len(g) < 10:
            continue
        d, t = g.dried.values.astype(bool), g[tcol].values
        idx = [i for i in range(len(d) - 1) if d[i] and d[i + 1]]
        if not idx or idx[0] == 0:
            continue
        i = idx[0]
        step = np.median(np.diff(t))
        if t[i] - t[i - 1] > 2.1 * step:
            continue
        x, y = g.x_rel_mm.values[i], g.y_rel_mm.values[i]
        rows.append({"track_id": tid, "drying_time_h": t[i],
                     "last_wet_h": t[i - 1],
                     "x_rel_mm": x, "y_rel_mm": y,
                     "distance_from_centre_mm": math.hypot(x, y),
                     "distance_fraction_of_radius": math.hypot(x, y) / dish_radius_mm,
                     "start_eq_diameter_mm": g.eq_diameter_mm.values[0],
                     "dry_eq_diameter_mm": g.eq_diameter_mm.values[-1]})
    return pd.DataFrame(rows)


def paint_drying_map(fr, g, dr):
    """Paint each bead of one photo with its drying time (viridis: earliest drying time =
    purple, latest = yellow). Uses that photo's Cellpose outlines; the bead -> drying time
    link is the track_id. Returns the painted photo (RGB) cropped to the dish, and the
    number of beads painted.
      coloured fill  bead with a drying time (from 'Drying time per bead')
      grey outline   bead measured in this photo but without a drying time
      orange outline in the outer band (not measured)"""
    import matplotlib
    tc = "drying_time_h"
    cmap = matplotlib.colormaps["viridis"]
    t_lo, t_hi = np.percentile(dr[tc], COLOUR_RANGE_PERCENTILES)
    t_of = dict(zip(dr.track_id, dr[tc]))
    label_t = {int(r.label): t_of.get(r.track_id) for r in g.itertuples()}
    img = cv2.imread(fr["path"])
    paint = img.copy()
    painted = np.zeros(img.shape[:2], np.uint8)          # where colour goes
    lw = max(2, int(img.shape[1] / 1500))
    n_col = 0
    for b in fr["beads"]:
        cs = outline(fr, b["label"])
        t = label_t.get(b["label"])
        if b["rim_excluded"]:
            cv2.polylines(img, cs, True, OVERLAY_COLOURS["rim"], lw, cv2.LINE_AA)
        elif t is None or pd.isna(t):
            cv2.polylines(img, cs, True, (150, 150, 150), lw, cv2.LINE_AA)
        else:
            r_, g_, b_ = cmap(np.clip((t - t_lo) / max(t_hi - t_lo, 1e-9), 0, 1))[:3]
            col = (int(255 * b_), int(255 * g_), int(255 * r_))
            cv2.fillPoly(paint, cs, col)
            cv2.fillPoly(painted, cs, 1)
            cv2.polylines(img, cs, True, col, lw, cv2.LINE_AA)
            n_col += 1
    inside = painted.astype(bool)
    img[inside] = cv2.addWeighted(paint, DRYING_MAP_ALPHA, img, 1 - DRYING_MAP_ALPHA, 0)[inside]
    x, y, r = fr["dish"]
    cv2.circle(img, (x, y), r, (0, 255, 255), lw)
    h, w = img.shape[:2]
    m_ = int(1.04 * r)                                   # the whole dish, a little margin
    img = img[max(0, y - m_): min(h, y + m_), max(0, x - m_): min(w, x + m_)]
    img = cv2.resize(img, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return img[:, :, ::-1].copy(), n_col                 # BGR -> RGB for matplotlib


def plot_drying_map(dr, painted, n_col, fr, png, title):
    """drying_map.png. Left: the painted photo (paint_drying_map) with its colour scale.
    Right: drying time vs distance from the dish centre, each bead drawn where it is (no
    jitter: drying times are photo times, so beads sharing one form rows), the median of 5
    equal rings, and Spearman rho. Position = where the bead was when it turned yellow."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from scipy.stats import spearmanr
    tc = "drying_time_h"
    t_lo, t_hi = np.percentile(dr[tc], COLOUR_RANGE_PERCENTILES)
    rho = spearmanr(dr.distance_fraction_of_radius, dr[tc])[0]
    edges = np.linspace(0, 1, 6)
    ring = pd.cut(dr.distance_fraction_of_radius, edges, include_lowest=True)
    med = dr.groupby(ring, observed=True)[tc].median()
    mid = np.array([(iv.left + iv.right) / 2 for iv in med.index])

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.6), gridspec_kw=dict(width_ratios=[1.1, 1]))
    a1.imshow(painted)
    a1.axis("off")
    sm = plt.cm.ScalarMappable(cmap="viridis", norm=matplotlib.colors.Normalize(t_lo, t_hi))
    ext = {(True, True): "both", (True, False): "min", (False, True): "max"}.get(
        ((dr[tc] < t_lo).any(), (dr[tc] > t_hi).any()), "neither")   # arrow = beads beyond
    fig.colorbar(sm, ax=a1, fraction=0.046, pad=0.02, extend=ext).set_label("Drying time (h)")
    rim_rgb = tuple(c / 255 for c in OVERLAY_COLOURS["rim"][::-1])
    a1.legend(handles=[Line2D([], [], color="0.6", lw=1.5, label="no drying time"),
                       Line2D([], [], color=rim_rgb, lw=1.5,
                              label=f"outer {100 - 100 * RIM_EXCLUDE:.0f} % band (not measured)")],
              loc="upper left", bbox_to_anchor=(0, -0.01), ncol=2, frameon=False, fontsize=8)
    a1.set_title(f"painted on {fr['item']['file']} (t = {fr['elapsed']:.1f} h), "
                 f"{n_col} beads", loc="left", fontsize=9)

    a2.scatter(dr.distance_fraction_of_radius, dr[tc], s=12, color="#4C72B0", alpha=0.45,
               edgecolors="none", label=f"single bead (n = {len(dr)})")
    a2.plot(mid, med.values, "D-", color="black", ms=5, lw=1.2, label="ring median")
    a2.set_xlabel("Distance from dish centre (fraction of radius)")
    a2.set_ylabel(f"Drying time (h)")
    a2.set_xlim(-0.03, 1.03)
    a2.text(0.98, 0.97, f"Spearman \u03c1 = {rho:.2f}", transform=a2.transAxes, ha="right", va="top")
    a2.legend(loc="lower left", frameon=False)
    a2.grid(True, color="0.88", linewidth=0.6)
    a2.set_axisbelow(True)
    a2.spines[["top", "right"]].set_visible(False)
    a2.set_title("drying time vs position (where each bead turned yellow)", loc="left", fontsize=9)
    fig.suptitle(f"{title}: when each bead dried", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(png, dpi=200)
    plt.close(fig)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else INPUT_FOLDER
    if not os.path.isdir(root) and os.path.isdir(os.path.join(INPUT_FOLDER, root)):
        root = os.path.join(INPUT_FOLDER, root)          # a bare sample name, as in steps 2-3
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        sys.exit(f"Folder not found: {root}")
    has_imgs = any(f.lower().endswith(IMAGE_EXT) for f in os.listdir(root))
    samples = [root] if has_imgs else sorted(
        os.path.join(root, d) for d in os.listdir(root)
        if os.path.isdir(os.path.join(root, d)) and not d.endswith("_analysis")
        and any(f.lower().endswith(IMAGE_EXT) for f in os.listdir(os.path.join(root, d))))
    if not samples:
        sys.exit("No photos found.")
    for f in samples:
        own = SAMPLE_SETTINGS.get(os.path.basename(f.rstrip("\\/")), {})
        unknown = [k for k in own if k not in globals() or not k.isupper()]
        if unknown:
            sys.exit(f"SAMPLE_SETTINGS: unknown setting(s) {unknown} for {f}")
        saved = {k: globals()[k] for k in own}
        globals().update(own)                  # this sample only ...
        if own:
            print(f"\nsample-specific settings for {os.path.basename(f)}: {own}")
        try:
            analyse_sample(f)
        finally:
            globals().update(saved)            # ... the next sample gets the defaults again
    print("\nDone.")


if __name__ == "__main__":
    main()
