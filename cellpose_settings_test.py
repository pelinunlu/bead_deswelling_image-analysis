"""
cellpose_settings_test.py  -  try Cellpose settings on a few photos of ONE sample.

Uses the functions of bead_drying_cellpose.py (keep both scripts in the same folder) and
changes nothing in your results: masks and overlays go to
    results\\<sample>_analysis\\settings_test\\
One overlay per photo and setting: <photo>__<setting>.jpg, plus settings_test.csv with the
number of beads found, how many are called dried, and their median size.

Look at the overlays: the right setting outlines every bead (flakes included) without
drawing outlines around empty dish, splitting one bead into two, or making the outlines
visibly larger than the bead. Then put that setting for this sample only into
SAMPLE_SETTINGS of bead_drying_cellpose.py; every other sample keeps the defaults.

Run (Command Prompt, in the scripts folder):
  "<path to python.exe>" cellpose_settings_test.py "2_alg+0.2M NO3"
"""

# ----------------------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------------------
SAMPLE = "2_alg+0.2M NO3"
PHOTOS_AT_H = [30, 34, 41]          # photos nearest these times (h from the first photo)
SETTINGS = {                        # name -> (CELLPOSE_SCALE, flow threshold, cellprob threshold)
    # round 1 (29 Dec, 2_alg+0.2M NO3, beads at 41 h): A current 73, B looser 168, C more
    # pixels 57, D both 123, E many pixels 64 -> more pixels hurts, looser helps.
    # Round 2 separates the two "looser" knobs and tries fewer pixels.
    "A_current":         (0.4, 0.4, 0.0),
    "B_looser":          (0.4, 0.8, -2.0),
    "F_flow_only":       (0.4, 0.8, 0.0),    # looser shape check, detection as default
    "G_flow_max":        (0.4, 1.2, 0.0),
    "H_looser_more":     (0.4, 1.0, -3.0),
    "I_fewer_pixels":    (0.3, 0.8, -2.0),
    "J_fewer_looser":    (0.3, 1.0, -3.0),
}
# ----------------------------------------------------------------------------

import os
import sys

import cv2
import numpy as np
import pandas as pd

import bead_drying_cellpose as bd

if len(sys.argv) > 1:
    SAMPLE = sys.argv[1]
folder = os.path.join(bd.INPUT_FOLDER, SAMPLE)
out = os.path.join(bd.OUTPUT_FOLDER, f"{SAMPLE}_analysis", "settings_test")
os.makedirs(os.path.join(out, "masks"), exist_ok=True)

files = sorted(f for f in os.listdir(folder) if f.lower().endswith(bd.IMAGE_EXT))
items = sorted((bd.capture_time(os.path.join(folder, f))[0], os.path.join(folder, f)) for f in files)
t0 = items[0][0]
hours = np.array([(t - t0).total_seconds() / 3600 for t, _ in items])
picked = sorted({int(np.argmin(abs(hours - h))) for h in PHOTOS_AT_H})
print(f"{SAMPLE}: {len(items)} photos; testing "
      + ", ".join(f"{os.path.basename(items[i][1])} ({hours[i]:.1f} h)" for i in picked))

# dish rim: found on all photos together, exactly as in the full analysis
dishes = bd.locate_dishes([p for _, p in items])

rows = []
for name, (scale, ft, cp) in SETTINGS.items():
    bd.CELLPOSE_SCALE, bd.CELLPOSE_FLOW_THRESHOLD, bd.CELLPOSE_CELLPROB_THRESHOLD = scale, ft, cp
    for i in picked:
        path = items[i][1]
        stem = os.path.splitext(os.path.basename(path))[0]
        res = bd.analyse_photo(path, os.path.join(out, "masks"), dishes[i])
        ok = [b for b in res["beads"] if not b["rim_excluded"]]
        size_px = [b["size_px_in_cellpose_image"] / scale for b in ok]   # full-photo px
        img = bd.draw_overlay(res, [f"{SAMPLE} | {stem} | t = {hours[i]:.1f} h",
                                    f"{name}: scale {scale}, flow {ft}, cellprob {cp}",
                                    f"beads {len(ok)}, dried {sum(b['dried'] for b in ok)}"])
        cv2.imwrite(os.path.join(out, f"{stem}__{name}.jpg"), img,
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        rows.append(dict(photo=stem, time_h=round(hours[i], 2), setting=name, scale=scale,
                         flow_threshold=ft, cellprob_threshold=cp, beads=len(ok),
                         dried=sum(b["dried"] for b in ok),
                         median_size_full_photo_px=round(float(np.median(size_px)), 1)
                         if size_px else None))
        print(f"  {name:16s} {stem}  beads {len(ok):4d}  dried {rows[-1]['dried']:4d}", flush=True)

tab = pd.DataFrame(rows)
tab.to_csv(os.path.join(out, "settings_test.csv"), index=False)
print("\n" + tab.pivot(index="setting", columns="photo", values="beads").to_string())
print(f"\noverlays and settings_test.csv in {out}")
