"""
bead_size_tables.py  -  STEP 2 of 3: calculations only, no plotting.

Reads one sample's bead_analysis.xlsx (made by STEP 1, bead_drying_cellpose.py) and writes
the tables that STEP 3 (origin_bead_size_plots.py, in Origin) plots. Every number that
ends up in a graph is in one of these sheets, so you can open and check them in Excel
or in Origin before anything is drawn.

Run it in a normal Command Prompt (any Python with pandas + openpyxl):
    "C:\\Users\\pelinn\\Desktop\\vs code\\beads_env\\Scripts\\python.exe" bead_size_tables.py
or give another sample folder name as an argument:
    ... bead_size_tables.py "3_ alg + 0.2 M cacl2"

Output: ONE Excel file per sample, results\\<sample>_analysis\\bead_size_tables.xlsx
(the first sheet, "Read me", explains every other sheet):

  hist_all           column A = bin centre (mm); then one column per photo = number of
                     beads in that size bin (all beads used in the summary)
  hist_dried         same layout, dried (yellow) beads only
  per_photo_summary  one row per photo: time, n, median, percentiles, % dried
  tracks_clock       column A = time (h); then one column per tracked bead = its d_eq
  tracks_aligned     two columns per bead: time from turning yellow (h), d / d0
  aligned_median     median, IQR and n of d/d0 per 1 h step of "time from yellow"
  bead_info          one row per bead of tracks_clock: drying time, position, and the
                     colour its line gets in Origin (viridis, same scale as
                     drying_map.png; grey = no drying time)
  drying_position    one row per bead with a drying time: where it was when it dried
                     (y flipped so up = up in the photo), distance from centre
  ring_medians       median drying time in 5 equal rings from centre to rim
  colour_bar         the drying-time colour scale in 60 steps (colour bar in Origin)
  shape_per_photo    one row per photo: median aspect ratio (all, wet, dried beads),
                     circularity and solidity, each beside the value a PERFECT circle of
                     the same pixel size gets (pixel effect reference)

% dried per photo is plotted straight from the Summary sheet of bead_analysis.xlsx.
"""

# ----------------------------------------------------------------------------
# SETTINGS - change these, nothing below should need editing
# ----------------------------------------------------------------------------
RESULTS_FOLDER = r"C:\Users\pelinn\Desktop\image analysis\results"
SAMPLE = "2.5_ alg + 0.2 M cacl2"     # sample folder name (without "_analysis")
BIN_WIDTH_MM = 0.05                   # histogram bin width
BIN_MIN_MM, BIN_MAX_MM = 0.9, 4.3     # histogram range; None = from the data
MAX_FIRST_SEEN_H = 1.5                # aligned curves: only beads tracked from the start,
                                      # so their first diameter is the fresh size (d0)
ALIGN_STEP_H = 1.0                    # step for the median of the aligned curves
MIN_BEADS_FOR_MEDIAN = 50             # aligned median only where this many beads contribute
MIN_BEADS_FOR_SHAPE = 20              # shape_per_photo: the wet / dried aspect-ratio medians
                                      # only where that group has this many beads (a median of
                                      # a handful of beads jumps about; left empty otherwise)
NO_DRYING_COLOUR = "#b4b4b4"          # line colour of beads that have no drying time
ONLY_COMPLETE_TRACKS = True           # track graphs: DRAW a line only for beads used in EVERY
                                      # photo (no broken lines). False = draw every bead seen in
                                      # >= 5 photos. This changes only which lines are drawn: the
                                      # median lines, histograms and per-photo statistics always
                                      # use all beads.
COLOUR_RANGE_PERCENTILES = (2, 98)    # drying-time colours: scale stretched over these
                                      # percentiles of the drying times (as drying_map.png);
                                      # the few beads outside get the end colour. (0, 100) =
                                      # earliest to latest drying time
INCLUDE_RIM_BEADS = False             # True = also count the objects in the outer rim zone
                                      # (rim_excluded in bead_analysis.xlsx) in the histograms and
                                      # per-photo statistics. They have no track, so they never
                                      # get a line. See "Read me" for why the default is False.
# ----------------------------------------------------------------------------

import os
import sys

import numpy as np
import pandas as pd

if len(sys.argv) > 1:
    # the sample folder's name; also accepts "samples\<name>", a leading "\" or a full path
    SAMPLE = os.path.basename(sys.argv[1].strip().rstrip("\\/"))
folder = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis")
out_xlsx = os.path.join(folder, "bead_size_tables.xlsx")
sheets = {}                       # sheet name -> table; all written to out_xlsx at the end

# --- 1. read the bead table ---------------------------------------------------
xlsx_in = os.path.join(folder, "bead_analysis.xlsx")
beads = pd.read_excel(xlsx_in, sheet_name="All beads")
drying = pd.read_excel(xlsx_in, sheet_name="Drying time per bead").set_index("track_id")
tcol = [c for c in beads.columns if c.startswith("elapsed_")][0]       # e.g. elapsed_h

# Same beads as the Summary sheet: inside the rim, no sudden size jump.
used = beads[beads["used_in_summary"] == True].copy()                   # noqa: E712
# Beads for the histograms and per-photo statistics: the same, plus (if asked) the rim zone.
stats = (beads[(beads["used_in_summary"] == True) | (beads["rim_excluded"] == True)].copy()  # noqa: E712
         if INCLUDE_RIM_BEADS else used)
photos = (used[["file", tcol]].drop_duplicates().sort_values(tcol))
times = photos[tcol].to_numpy()
labels = [f"{t:.2f} h" for t in times]          # column headers, one per photo
print(f"{SAMPLE}: {len(photos)} photos, {stats.groupby('file').size().min()}-"
      f"{stats.groupby('file').size().max()} beads per photo"
      f"{' (rim zone included)' if INCLUDE_RIM_BEADS else ''}")

# --- 2. histograms per photo --------------------------------------------------
lo = BIN_MIN_MM if BIN_MIN_MM is not None else np.floor(stats.eq_diameter_mm.min() * 10) / 10
hi = BIN_MAX_MM if BIN_MAX_MM is not None else np.ceil(stats.eq_diameter_mm.max() * 10) / 10
edges = np.arange(lo, hi + BIN_WIDTH_MM / 2, BIN_WIDTH_MM)
centres = (edges[:-1] + edges[1:]) / 2
outside = ((stats.eq_diameter_mm < lo) | (stats.eq_diameter_mm > hi)).sum()
print(f"bins: {len(centres)} of {BIN_WIDTH_MM} mm from {lo} to {hi} mm; "
      f"{outside} bead-measurements fall outside this range and are not counted")

hist_all = pd.DataFrame({"d_eq bin centre (mm)": centres.round(4)})
hist_dry = hist_all.copy()
for f, t, lab in zip(photos.file, times, labels):
    d = stats[stats.file == f]
    hist_all[lab] = np.histogram(d.eq_diameter_mm, edges)[0]
    hist_dry[lab] = np.histogram(d.loc[d.dried == True, "eq_diameter_mm"], edges)[0]  # noqa: E712
sheets["hist_all"], sheets["hist_dried"] = hist_all, hist_dry

# --- 3. one summary row per photo ---------------------------------------------
g = stats.groupby(tcol)
summ = pd.DataFrame({
    "time (h)": times,
    "file": photos.file.to_numpy(),
    "n beads": g.size().reindex(times).to_numpy(),
    "median d_eq (mm)": g.eq_diameter_mm.median().reindex(times).to_numpy(),
    "p10 (mm)": g.eq_diameter_mm.quantile(0.10).reindex(times).to_numpy(),
    "p25 (mm)": g.eq_diameter_mm.quantile(0.25).reindex(times).to_numpy(),
    "p75 (mm)": g.eq_diameter_mm.quantile(0.75).reindex(times).to_numpy(),
    "p90 (mm)": g.eq_diameter_mm.quantile(0.90).reindex(times).to_numpy(),
    "dried (%)": (100 * g.dried.mean()).reindex(times).to_numpy(),
}).round(4)
sheets["per_photo_summary"] = summ

# --- 4. every tracked bead against clock time ----------------------------------
# One row per photo, one column per bead (empty where the bead was not found).
clock = used.pivot_table(index=tcol, columns="track_id", values="eq_diameter_mm")
clock = clock.reindex(times)
# Which beads get a LINE. The black median line is NOT computed from these: it is
# "median d_eq (mm)" of per_photo_summary (all beads), so hiding lines cannot shift it.
if ONLY_COMPLETE_TRACKS:
    keep = clock.columns[clock.notna().all()]               # beads used in every photo
else:
    keep = clock.columns[clock.notna().sum() >= 5]          # beads seen in >= 5 photos
n_seen5 = int((used.groupby("track_id").size() >= 5).sum())
clock = clock[keep]
clock.columns = [f"bead {int(c)}" for c in clock.columns]
clock.insert(0, "time (h)", times)
sheets["tracks_clock"] = clock.round(4)
print(f"tracks_clock: lines for {clock.shape[1] - 1} beads "
      f"{'used in every photo' if ONLY_COMPLETE_TRACKS else 'seen in at least 5 photos'} "
      f"(of {n_seen5} beads seen in at least 5 photos); median line from all beads")

# --- 4b. one row per bead: drying time and the colour of its line ---------------
# Colour = drying time on the viridis scale, stretched over COLOUR_RANGE_PERCENTILES of the
# drying times, exactly as in drying_map.png (purple = dried first, yellow = last).
import matplotlib
from matplotlib.colors import to_hex
viridis = matplotlib.colormaps["viridis"]
t_lo, t_hi = (float(v) for v in np.percentile(drying["drying_time_h"], COLOUR_RANGE_PERCENTILES))
n_beyond = int(((drying["drying_time_h"] < t_lo) | (drying["drying_time_h"] > t_hi)).sum())
info_rows = []
for c in keep:
    has = c in drying.index
    t_dry = drying.loc[c, "drying_time_h"] if has else np.nan
    info_rows.append({
        "bead": f"bead {int(c)}",
        "drying time (h)": round(float(t_dry), 4) if has else np.nan,
        "distance from centre (fraction of radius)":
            round(float(drying.loc[c, "distance_fraction_of_radius"]), 4) if has else np.nan,
        "line colour": to_hex(viridis(float(np.clip((t_dry - t_lo) / max(t_hi - t_lo, 1e-9), 0, 1))))
                       if has else NO_DRYING_COLOUR,
    })
sheets["bead_info"] = pd.DataFrame(info_rows)
print(f"bead_info: colour scale {t_lo:.1f}-{t_hi:.1f} h (percentiles {COLOUR_RANGE_PERCENTILES}, "
      f"{n_beyond} beads beyond it get the end colour); "
      f"{sum(pd.isna(r['drying time (h)']) for r in info_rows)} beads without a drying time stay grey")

# colour_bar: the same viridis scale in 60 steps, for the colour bar drawn in Origin
_f = np.linspace(0, 1, 60)
sheets["colour_bar"] = pd.DataFrame({"fraction": _f.round(4),
                                     "drying time (h)": (t_lo + _f * (t_hi - t_lo)).round(4),
                                     "colour": [to_hex(viridis(v)) for v in _f]})

# --- 5. each bead aligned to the moment it turned yellow -----------------------
# x = time - that bead's drying time (from the 'Drying time per bead' sheet)
# y = diameter / that bead's first diameter (d0)
first_seen = used.groupby("track_id")[tcol].min()
# ok_ids: every bead with a drying time tracked from the start -> the median line.
# line_ids: those of them that also get a line (ONLY_COMPLETE_TRACKS: no gaps).
ok_ids = [i for i in drying.index if i in first_seen.index and first_seen[i] <= MAX_FIRST_SEEN_H]
line_ids = set(i for i in ok_ids if not ONLY_COMPLETE_TRACKS or i in set(keep))
print(f"aligned: median from {len(ok_ids)} beads with a drying time, tracked from "
      f"<= {MAX_FIRST_SEEN_H} h ({len(drying) - len(ok_ids)} left out); lines drawn for "
      f"{len(line_ids)}{' (used in every photo)' if ONLY_COMPLETE_TRACKS else ''}")
cols, long_rows = {}, []
for i in ok_ids:
    b = used[used.track_id == i].sort_values(tcol)
    d0 = b.eq_diameter_mm.iloc[0]
    x = (b[tcol] - drying.loc[i, "drying_time_h"]).to_numpy()
    y = (b.eq_diameter_mm / d0).to_numpy()
    if i in line_ids:
        cols[f"bead {int(i)} t-t_yellow (h)"] = pd.Series(x.round(4))
        cols[f"bead {int(i)} d/d0"] = pd.Series(y.round(4))
    long_rows.append(pd.DataFrame({"x": x, "y": y}))
sheets["tracks_aligned"] = pd.DataFrame(cols)

al = pd.concat(long_rows)
al["step"] = (al.x / ALIGN_STEP_H).round() * ALIGN_STEP_H
st = al.groupby("step").y
med = pd.DataFrame({"t-t_yellow (h)": st.median().index,
                    "median d/d0": st.median().to_numpy(),
                    "IQR d/d0": (st.quantile(0.75) - st.quantile(0.25)).to_numpy(),
                    "n beads": st.size().to_numpy()})
med = med[med["n beads"] >= MIN_BEADS_FOR_MEDIAN].round(4)
sheets["aligned_median"] = med

# --- 5b. drying time vs position (same calculation as the right half of drying_map.png) --
# Position = where the bead was in the photo in which it turned yellow; 5 rings of equal width from centre (0)
# to rim (1); y_rel_mm is image-style (down = +), so it is flipped for a map seen from above.
R_DISH_MM = float((drying["distance_from_centre_mm"] / drying["distance_fraction_of_radius"]).median())
dp = drying.reset_index()
dpos = pd.DataFrame({
    "bead": [f"bead {int(i)}" for i in dp["track_id"]],
    "x (mm, from centre)": dp["x_rel_mm"].round(4),
    "y (mm, from centre, up = up)": (-dp["y_rel_mm"]).round(4),
    "distance from centre (fraction of radius)": dp["distance_fraction_of_radius"].round(4),
    "drying time (h)": dp["drying_time_h"].round(4),
})
sheets["drying_position"] = dpos
ring_edges = np.linspace(0, 1, 6)
ring = pd.cut(dp["distance_fraction_of_radius"], ring_edges, include_lowest=True)
rg = dp.groupby(ring, observed=True)["drying_time_h"]
sheets["ring_medians"] = pd.DataFrame({
    "ring centre (fraction of radius)": [round((iv.left + iv.right) / 2, 2) for iv in rg.median().index],
    "ring from - to": [f"{max(iv.left, 0):.1f} - {iv.right:.1f}" for iv in rg.median().index],
    "median drying time (h)": rg.median().round(4).to_numpy(),
    "n beads": rg.size().to_numpy()})
rho = dp["distance_fraction_of_radius"].corr(dp["drying_time_h"], method="spearman")
print(f"drying_position: {len(dpos)} beads, dish radius {R_DISH_MM:.2f} mm, Spearman rho {rho:.2f}")

# --- 5c. shape per photo, with a perfect-circle reference ------------------------
# Shape is measured on the Cellpose outline, in the photo shrunk by CELLPOSE_SCALE. As a bead
# shrinks it covers fewer pixels, and a pixelated circle is less "round" by these measures:
# a perfect circle 60 px across has solidity 0.98, one 21 px across 0.97. To show how much of
# a trend is only that, each bead is paired with the value a perfect digital circle of its own
# size (size_px_in_cellpose_image) gets, and the median of those is the reference line.
# The circles are drawn as in a mask: a pixel belongs to the circle when its centre lies inside;
# 40 random sub-pixel centre positions per size, fixed seed, so every run gives the same table.
from skimage.measure import regionprops


def perfect_circle_table(sizes):
    rng = np.random.default_rng(0)
    out = []
    for dpx in sizes:
        r, n = dpx / 2, int(np.ceil(dpx)) + 6
        yy, xx = np.mgrid[0:n, 0:n] + 0.5
        vals = []
        for _ in range(40):
            cx, cy = n / 2 + rng.uniform(-0.5, 0.5, 2)
            m = ((xx - cx) ** 2 + (yy - cy) ** 2 <= r * r).astype(int)
            rp = regionprops(m)[0]
            per = rp.perimeter_crofton
            vals.append((rp.axis_major_length / max(rp.axis_minor_length, 1e-6),
                         min(1.0, 4 * np.pi * rp.area / per ** 2), rp.solidity))
        out.append(np.median(vals, axis=0))
    return np.array(out)


_sz = np.arange(6, 121, 1.0)                  # bead sizes seen are about 20-60 px
_ref = perfect_circle_table(_sz)
sh = stats.copy()
_px = sh["size_px_in_cellpose_image"].clip(_sz[0], _sz[-1])
sh["ref_ar"], sh["ref_circ"], sh["ref_sol"] = (np.interp(_px, _sz, _ref[:, j]) for j in range(3))
gs = sh.groupby(tcol)
wet, dry = sh[sh.dried != True], sh[sh.dried == True]                    # noqa: E712
n_wet = wet.groupby(tcol).size().reindex(times).fillna(0).astype(int)
n_dry = dry.groupby(tcol).size().reindex(times).fillna(0).astype(int)
ar_wet = wet.groupby(tcol).aspect_ratio.median().reindex(times).where(n_wet >= MIN_BEADS_FOR_SHAPE)
ar_dry = dry.groupby(tcol).aspect_ratio.median().reindex(times).where(n_dry >= MIN_BEADS_FOR_SHAPE)
shape = pd.DataFrame({
    "time (h)": times,
    "n beads": gs.size().reindex(times).to_numpy(),
    "n wet": n_wet.to_numpy(),
    "n dried": n_dry.to_numpy(),
    "median size in Cellpose image (px)": gs.size_px_in_cellpose_image.median().reindex(times).to_numpy(),
    "aspect ratio, all beads": gs.aspect_ratio.median().reindex(times).to_numpy(),
    "aspect ratio, wet beads": ar_wet.to_numpy(),
    "aspect ratio, dried beads": ar_dry.to_numpy(),
    "aspect ratio, perfect circle": gs.ref_ar.median().reindex(times).to_numpy(),
    "circularity, all beads": gs.circularity.median().reindex(times).to_numpy(),
    "circularity, perfect circle": gs.ref_circ.median().reindex(times).to_numpy(),
    "solidity, all beads": gs.solidity.median().reindex(times).to_numpy(),
    "solidity, perfect circle": gs.ref_sol.median().reindex(times).to_numpy(),
}).round(4)
sheets["shape_per_photo"] = shape
print(f"shape_per_photo: wet median from {int((n_wet >= MIN_BEADS_FOR_SHAPE).sum())} photos, "
      f"dried median from {int((n_dry >= MIN_BEADS_FOR_SHAPE).sum())} photos "
      f"(>= {MIN_BEADS_FOR_SHAPE} beads); solidity {shape['solidity, all beads'].iloc[0]:.3f} -> "
      f"{shape['solidity, all beads'].iloc[-1]:.3f}, perfect circle "
      f"{shape['solidity, perfect circle'].iloc[0]:.3f} -> {shape['solidity, perfect circle'].iloc[-1]:.3f}")

# --- 6. write everything into one Excel file, "Read me" sheet first -------------
readme = pd.DataFrame([
    ["hist_all", "a size bin of BIN_WIDTH_MM (column A = bin centre, mm)",
     "one photo (header = time)", "number of beads in that bin, all beads used in the Summary",
     "histogram bars (all beads), one column per GIF frame"],
    ["hist_dried", "same bins", "same photos", "number of dried (yellow) beads in that bin",
     "histogram bars (dried beads)"],
    ["per_photo_summary", "one photo", "a statistic",
     "n, median, 10/25/75/90th percentile, % dried (all beads, also those without a line)",
     "BeadHist GIF frame text; black median line in BeadTracks"],
    ["tracks_clock", "one photo (column A = time, h)",
     "one bead that gets a line (ONLY_COMPLETE_TRACKS: used in every photo; else seen in >= 5 photos)",
     "that bead's equivalent diameter (mm), empty if not found",
     "BeadTracks: one line per bead, coloured by drying time"],
    ["tracks_aligned", "one photo of that bead", "two per bead: time from turning yellow (h), d/d0",
     "d0 = the bead's first diameter; beads tracked from <= MAX_FIRST_SEEN_H that get a line",
     "BeadAligned: one line per bead, aligned to its own drying"],
    ["aligned_median", "one ALIGN_STEP_H step of time from yellow", "a statistic",
     "median and IQR of d/d0 over ALL beads tracked from <= MAX_FIRST_SEEN_H (also those without "
     "a line), number of beads (rows with < MIN_BEADS_FOR_MEDIAN dropped)",
     "black median line in BeadAligned"],
    ["bead_info", "one bead (same beads as tracks_clock)", "a property",
     "drying time (h), distance from centre, line colour (viridis over the "
     "colour scale of the settings, as in drying_map.png; grey = no drying time)",
     "colour of each bead's line in both track graphs"],
    ["colour_bar", "one step of the colour scale", "a property",
     "drying time (h) and its viridis colour, from the earliest to the latest drying time",
     "colour bar inside BeadTracks and BeadAligned"],
    ["drying_position", "one bead with a drying time", "a property",
     "x, y where it was when it turned yellow (mm from the dish centre, y flipped so up = up in "
     "the photo), distance from centre (fraction of radius), drying time (h)",
     "DryingVsDistance points; colour-scale ends"],
    ["ring_medians", "one ring (5 equal rings from centre to rim)", "a statistic",
     "median drying time and number of beads in that ring", "DryingVsDistance ring-median line"],
    ["shape_per_photo", "one photo", "a statistic",
     "median aspect ratio of all, wet and dried beads (wet / dried left empty where that group has "
     "< MIN_BEADS_FOR_SHAPE beads), median circularity and solidity; each 'perfect circle' column is "
     "the median, over that photo's beads, of the value a perfect digital circle of the bead's own "
     "pixel size gets (pixel effect only: a gap between a measure and its perfect-circle line is real "
     "shape, a shared trend is pixels); median bead size in the Cellpose image (px)",
     "TimeAspect and TimeCircularity graphs"],
    ["(Summary sheet of bead_analysis.xlsx)", "one photo", "a statistic",
     "pct_dried (TimeDried graph), beads_in_dish (TimeCount); 'check' marks photos with a warning",
     "time-course graphs"],
    ["(rim zone)", "", "", "Objects whose outline reaches past 96 % of the dish radius are "
     "rim_excluded in bead_analysis.xlsx. Checked on the 2.5 % and 3 % / 0.2 M samples: the same "
     "bead measures 2-3 % larger just inside the rim zone than one photo later just outside it, "
     "the yellow check calls only 32-38 % of them dried after 25 h (82-84 % elsewhere), and "
     "counting them moves the per-photo median by at most 0.02 mm. Hence INCLUDE_RIM_BEADS = False.",
     ""],
], columns=["sheet", "one row is", "one column is", "values", "used for"])
settings = pd.DataFrame({"setting": ["sample", "source file", "BIN_WIDTH_MM", "bin range (mm)",
                                     "MAX_FIRST_SEEN_H", "ALIGN_STEP_H", "MIN_BEADS_FOR_MEDIAN", "MIN_BEADS_FOR_SHAPE",
                                     "ONLY_COMPLETE_TRACKS", "INCLUDE_RIM_BEADS",
                                     "dish radius (mm)", "Spearman rho, drying time vs distance",
                                     "colour scale (h)",
                                     "beads used", "made"],
                         "value": [SAMPLE, xlsx_in, BIN_WIDTH_MM, f"{lo} to {hi}", MAX_FIRST_SEEN_H,
                                   ALIGN_STEP_H, MIN_BEADS_FOR_MEDIAN, MIN_BEADS_FOR_SHAPE, ONLY_COMPLETE_TRACKS,
                                   INCLUDE_RIM_BEADS, round(R_DISH_MM, 3), round(rho, 3),
                                   f"{t_lo:.1f} to {t_hi:.1f} (percentiles {COLOUR_RANGE_PERCENTILES[0]}-"
                                   f"{COLOUR_RANGE_PERCENTILES[1]}; {n_beyond} beads beyond get the end colour)",
                                   "used_in_summary = True (inside the rim, no size jump)"
                                   + (" + rim zone in histograms/statistics" if INCLUDE_RIM_BEADS else ""),
                                   pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")]})
from openpyxl.styles import Alignment, Border, Font
from openpyxl.utils import get_column_letter


def style_header(row_cells, bold_cells):
    """Plain header (pandas adds borders and centring by default), bold where asked."""
    for c in row_cells:
        c.font = Font(bold=c in bold_cells)
        c.border = Border()
        c.alignment = Alignment()


def fit_columns(ws, dfs_and_rows):
    """Column width = longest text in that column (header or value) + 2 characters."""
    longest = {}
    for df, _ in dfs_and_rows:
        for j, col in enumerate(df.columns, start=1):
            vals = [str(col)] + [str(v) for v in df[col] if pd.notna(v)]
            longest[j] = max(longest.get(j, 0), max(len(v) for v in vals))
    for j, n in longest.items():
        ws.column_dimensions[get_column_letter(j)].width = n + 2


with pd.ExcelWriter(out_xlsx, engine="openpyxl") as xw:
    # "Read me": bold header row and bold first column (sheet / setting names)
    readme.to_excel(xw, sheet_name="Read me", index=False)
    srow = len(readme) + 2                       # settings table starts below, one blank row
    settings.to_excel(xw, sheet_name="Read me", index=False, startrow=srow)
    ws = xw.sheets["Read me"]
    style_header(ws[1], ws[1])
    style_header(ws[srow + 1], ws[srow + 1][:1])
    for c in ws["A"]:
        c.font = Font(bold=True)
    fit_columns(ws, [(readme, 0)])              # widths from the explanation table; long
    a = max(len(str(v)) for v in list(readme["sheet"]) + list(settings["setting"]))
    ws.column_dimensions["A"].width = a + 2     # settings values may run past their cell

    # data sheets: bold header row (histogram sheets: only the bin column header, since
    # the other headers are just photo times), widths fitted to the text
    for name, df in sheets.items():
        df.to_excel(xw, sheet_name=name, index=False)
        ws = xw.sheets[name]
        bold = ws[1][:1] if name in ("hist_all", "hist_dried") else ws[1]
        style_header(ws[1], bold)
        fit_columns(ws, [(df, 0)])
print(f"written: {out_xlsx}")
