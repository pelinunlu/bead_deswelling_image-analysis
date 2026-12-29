"""
origin_bead_size_plots.py  -  STEP 3 of 3: graphs in Origin (embedded Python, originpro).

Reads bead_size_tables.xlsx (STEP 2) and the Summary sheet of bead_analysis.xlsx (STEP 1)
into ONE Origin workbook, one sheet per table, builds these graphs from those sheets and
saves each as an image in results\\<sample>_analysis\\origin_graphs\\:

  Graph "BeadHist"     histogram of d_eq for one photo; Section 3 steps through all photos,
                       exports one PNG per photo and joins them into a GIF
  Graph "BeadTracks"   every tracked bead's d_eq against time + median (black); line colour
                       = drying time, with a colour bar inside the plot
  Graph "BeadAligned"  every bead's d/d0 against time from turning yellow + median
  Graphs "TimeAspect", "TimeCircularity", "TimeDried" (+ "TimeCount" if RUN_COUNT)
                       median shape per photo with perfect-circle reference lines (shape_per_photo
                       sheet), % dried (Summary sheet of bead_analysis.xlsx)
  Graph "DryingVsDistance"  drying time vs distance from the dish centre + ring medians
(The dish map is drawn on the real photo by bead_drying_cellpose.py: drying_map.png.)
One run makes 8 windows (1 workbook + 7 graphs). Start a new project (File > New > Project)
for each sample: your Origin edition shows 8 windows per project; more open locked.

Nothing is calculated here: every plotted number sits in a worksheet you can inspect.
To change a calculation (bins, which beads...), edit STEP 2 and rerun steps 2 and 3.
To change the look, edit the graph by hand in Origin and save it as a template (see the
TEMPLATE settings below), so the next run uses your styling.

HOW TO RUN (inside Origin)
  1. Once: Window > Script Window, type   pip -chk pandas pillow openpyxl   and press Enter
     (installs pandas, Pillow and openpyxl into Origin's own Python, if missing).
  2. Script Window, choosing the sample on the same line:
       beadsample$ = "3_ alg + 0.2 M cacl2"; run -pyf "C:\\Users\\pelinn\\Desktop\\image analysis\\origin_bead_size_plots.py";
     The sample name is the folder name in samples\\ (without "_analysis").
     Without  beadsample$ = ...;  the SAMPLE setting below is used. Origin keeps
     beadsample$ until it is closed, so a later plain "run -pyf ..." repeats that sample;
     beadsample$ = "";  clears it.
  Sections are independent after Section 1: set RUN_* below to False to skip one.
"""

# ----------------------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------------------
SAMPLE = "2.5_ alg + 0.2 M cacl2"  # used only when beadsample$ is not set (see HOW TO RUN)
RESULTS_FOLDER = r"C:\Users\pelinn\Desktop\image analysis\results"

RUN_HISTOGRAM_ANIMATION = True     # Section 3
REMAKE_HISTOGRAM_GIF = False       # False: if histogram_timelapse.gif already exists, draw the
                                   # histogram of the last photo only and skip the 45 PNG
                                   # exports; True: export every frame and rebuild the GIF
RUN_TRACKS = True                  # Section 4
RUN_ALIGNED = True                 # Section 5
RUN_TIME_COURSE = True             # Section 6 (shape_per_photo sheet + Summary of bead_analysis.xlsx)
RUN_COUNT = False                  # Section 6: beads-detected graph (quality check); True
                                   # makes a 9th window, which opens locked
RUN_DRYING_DISTANCE = True         # Section 7

# Sample colour code (alginate %, CaCl2 M) -> hex. Wet bars use the colour of SAMPLE,
# found from its folder name, e.g. "2.5_ alg + 0.2 M cacl2" -> (2.5, 0.2) -> #246374.
SAMPLE_COLOURS = {
    (3.0, 0.05): "#D4B2DD", (3.0, 0.1): "#BE8CCC", (3.0, 0.2): "#6B3579",
    (2.5, 0.05): "#A1D4E1", (2.5, 0.1): "#73BFD2", (2.5, 0.2): "#246374",
    (2.0, 0.05): "#FF7F7F", (2.0, 0.1): "#FF4040", (2.0, 0.2): "#900000",
}
DRY_COLOUR = "#9E8F68"             # dried (yellow) beads, all samples
START_COLOUR = "#737373"           # distribution at 0 h
MEDIAN_COLOUR = "#000000"
TRACK_TRANSPARENCY = 20            # 0-100 %, individual bead lines (colour = drying time,
                                   # from the bead_info sheet)
SYMBOL_SIZE = 5                    # size of every data-point symbol (all graphs)
ASPECT_COLOUR = "#1F77B4"          # time-course graphs
CIRC_COLOUR = "#9467BD"
SOLIDITY_COLOUR = "#595959"
DRIED_PCT_COLOUR = "#B8860B"
COUNT_COLOUR = "#737373"
WET_TRANSPARENCY = 50              # TimeAspect: wet beads = the aspect-ratio colour, see-through;
                                   # dried beads = DRY_COLOUR, as in the histograms
LEGEND_LINE_FRACTION = 0.065      # time graphs: y axis is raised so the legend has its own band
                                   # at the top (one legend line = this share of the plot height)
COLOUR_BAR_LINE_PT = 8            # width of the 60 segments that make the drying-time colour
                                   # bar in BeadTracks / BeadAligned (raise if gaps show)
REFERENCE_LINE_WIDTH_PT = 1.5      # "perfect circle" reference lines: dashed, no symbols, in the
REFERENCE_DASH = 1                 # colour of their measure (Origin line styles: 0 solid,
                                   # 1 dash, 2 dot, 3 dash-dot)
DISTANCE_POINT_COLOUR = "#4C72B0"  # single beads in DryingVsDistance
DISTANCE_POINT_TRANSPARENCY = 50

# Axis ranges (None = let Origin choose)
HIST_X = (0.9, 4.3, 0.5)           # from, to, step (mm)
HIST_Y_MAX = None                  # None = largest count in any photo + 5 %
INFO_LABEL_XY = "above"            # where the photo label goes in every GIF frame:
                                   # "above" = centred above the plot; (x, y) in axis units
                                   # (mm, count) to choose yourself; None = Origin's default.
                                   # Ignored when your template already holds a label "info".

# Graph templates: leave "" for Origin's default; after styling a graph by hand,
# right-click the page tab > Save Template As..., then put that name here.
# Fonts (e.g. Cambria Math 16), legend frame, axis styles, page size and the position and
# font of the photo label "info" are all kept by the template, so they need no code.
# What the script sets on every run: data, bar and line colours, axis titles, legend
# text, label text.
HIST_TEMPLATE = ""
TRACKS_TEMPLATE = ""
ALIGNED_TEMPLATE = ""
TIME_TEMPLATE = ""                 # used for every time-course graph
DISTANCE_TEMPLATE = ""

# GIF export
FRAME_WIDTH_PX = 1000              # width of each exported PNG frame
EXPORT_GRAPHS = True               # Section 8: save every graph of this run as an image in
                                   # results\<sample>_analysis\origin_graphs\ (overwritten
                                   # on each run)
EXPORT_TYPE = "png"                # "png", or a vector format Origin exports: "emf", "pdf", "svg"
EXPORT_WIDTH_PX = 1600             # image width (ignored by vector formats)
SAVE_PROJECT = False               # True: also save the Origin project as
                                   # results\<sample>_analysis\<sample>.opju. Off by default:
                                   # a rerun would overwrite a project you styled by hand
FRAME_MS = 350                     # time per frame in the GIF
LAST_FRAME_MS = 2500               # the last photo stays longer
# ----------------------------------------------------------------------------

import os
import time
import re

import numpy as np
import pandas as pd
import originpro as op


def sample_colour(sample):
    """Read alginate % and CaCl2 molarity from the folder name, look up the colour."""
    m = re.match(r"\s*([\d.]+)_?\s*alg\s*\+\s*([\d.]+)\s*M", sample, re.IGNORECASE)
    key = (float(m.group(1)), float(m.group(2))) if m else None
    if key not in SAMPLE_COLOURS:
        raise ValueError(f"No colour in SAMPLE_COLOURS for {sample!r} (read as {key}); "
                         "add it to the table in SETTINGS.")
    return SAMPLE_COLOURS[key]


def labtalk_string(name):
    """Value of a LabTalk string variable such as beadsample$ ("" if not set)."""
    try:
        import PyOrigin
        return (PyOrigin.LT_get_str(name) or "").strip().strip('"').strip()
    except Exception:
        return ""


_chosen = labtalk_string("beadsample")
if _chosen:
    SAMPLE = _chosen
print(f"Sample: {SAMPLE}  (from {'beadsample$' if _chosen else 'the SAMPLE setting'})")

_folder = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis")
if not os.path.isfile(os.path.join(_folder, "bead_size_tables.xlsx")):
    _have = sorted(d[:-len("_analysis")] for d in os.listdir(RESULTS_FOLDER)
                   if os.path.isfile(os.path.join(RESULTS_FOLDER, d, "bead_size_tables.xlsx")))
    raise FileNotFoundError(f"No bead_size_tables.xlsx for {SAMPLE!r} (run STEP 2, bead_size_tables.py, for it first). "
                            f"Samples that have one: {_have}")

WET_COLOUR = sample_colour(SAMPLE)
print(f"{SAMPLE}: wet bars {WET_COLOUR}, dried bars {DRY_COLOUR}")
_T0 = _T = time.time()


def took(what):
    """Print how long the last part took, so a slow part can be found and switched off."""
    global _T
    print(f"   [{what}: {time.time() - _T:.0f} s; {time.time() - _T0:.0f} s since start]", flush=True)
    _T = time.time()

TABLES = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis", "bead_size_tables.xlsx")
ANALYSIS = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis", "bead_analysis.xlsx")
FRAMES = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis", "origin_hist_frames")


GRAPHS_MADE = []                   # every graph page of this run, for Section 8


def new_graph(template):
    """New graph page from a saved template, or Origin's default one."""
    gp = op.new_graph(template=template) if template else op.new_graph()
    GRAPHS_MADE.append(gp)
    return gp


def style(plot, colour, transparency=None):
    plot.color = colour
    if transparency is not None:
        plot.transparency = transparency


def plot_on(gl, wks, coly, colx, type):
    """gl.add_plot, plus SYMBOL_SIZE for plots with symbols (y = line + symbol, s = scatter)."""
    p = gl.add_plot(wks, coly=coly, colx=colx, type=type)
    if type in ("y", "s"):
        p.set_cmd(f"-z {SYMBOL_SIZE}")  # LabTalk: set %C -z <size>
    return p


def label_above(gl, text, x_mid, y_top):
    """Text label centred at (x_mid, y_top) in axis units (put y_top just above the plot),
    so it never covers the data. Move it by hand or keep one in a template if you prefer."""
    lab = gl.add_label(text)
    try:
        lab.set_float("x", x_mid)
        lab.set_float("y", y_top)
    except Exception as e:
        print(f"could not place a label ({e}); move it by hand")
    return lab


def remove_legend(gl):
    lg = gl.label("Legend")
    if lg is not None:
        lg.remove()


def col(df, name):
    """Column index of a column header (clear error if a table is older than this script)."""
    if name not in df.columns:
        raise KeyError(f"column {name!r} not found; rerun the earlier step for {SAMPLE!r}")
    return list(df.columns).index(name)


# ============================================================================
# Section 1: load every sheet of bead_size_tables.xlsx into one workbook
# ============================================================================
book = op.new_book("w", lname=f"Bead size {SAMPLE}")
SHEETS = {}
_present = set(pd.ExcelFile(TABLES).sheet_names)
_wanted = [("hist_all", TABLES), ("hist_dried", TABLES),
           ("per_photo_summary", TABLES), ("tracks_clock", TABLES), ("tracks_aligned", TABLES),
           ("aligned_median", TABLES), ("bead_info", TABLES),
           ("drying_position", TABLES), ("ring_medians", TABLES), ("shape_per_photo", TABLES),
           ("colour_bar", TABLES),
           ("Summary", ANALYSIS)]          # Summary: the time-course numbers, one row per photo
for name, src in _wanted:
    if src == TABLES and name not in _present:
        print(f"sheet {name}: not in bead_size_tables.xlsx (rerun STEP 2 to get it); skipped")
        continue
    if src == ANALYSIS and not os.path.isfile(ANALYSIS):
        print(f"sheet {name}: bead_analysis.xlsx not found; skipped")
        continue
    df = pd.read_excel(src, sheet_name=name)
    wks = book[0] if not SHEETS else book.add_sheet()
    wks.name = name
    wks.from_df(df)                    # column headers become Long Names
    SHEETS[name] = (wks, df)
    print(f"sheet {name}: {df.shape[0]} rows x {df.shape[1]} columns", flush=True)

# Column roles (X / Y) so that Origin's own menus also plot these sheets correctly
for name in ["hist_all", "hist_dried", "tracks_clock"]:
    wks, df = SHEETS[name]
    wks.cols_axis("X" + "Y" * (df.shape[1] - 1))
wks, df = SHEETS["tracks_aligned"]
wks.cols_axis("XY" * (df.shape[1] // 2))


took("loading the sheets")


# ============================================================================
# Section 2 (helpers for Section 3): one histogram graph, redrawn per photo
# ============================================================================
# Layout of hist_all / hist_dried: column 0 = bin centre (mm), column k = photo k.
# The bars are drawn in this order, so the dried bars sit in front:
#   plot 1: 0 h distribution (grey line)   plot 2: all beads (wet colour)
#   plot 3: dried beads (dried colour)
# Where both overlap you therefore see dried at the bottom and wet above it,
# which looks the same as a stacked histogram without needing stacking settings.

def draw_photo(gl, k, old=None):
    """Draw (or redraw) the bars for photo column k; returns the two bar plots."""
    if old:
        for p in old:
            p.remove()
    wa, _ = SHEETS["hist_all"]
    wd, _ = SHEETS["hist_dried"]
    p_all = gl.add_plot(wa, coly=k, colx=0, type="c")
    p_dry = gl.add_plot(wd, coly=k, colx=0, type="c")
    for p, c in ((p_all, WET_COLOUR), (p_dry, DRY_COLOUR)):
        style(p, c)
        p.set_cmd("-vg 0")             # no gap between bars (LabTalk: set %C -vg 0)
    return p_all, p_dry


if RUN_HISTOGRAM_ANIMATION:
    wa, dfa = SHEETS["hist_all"]
    summ = SHEETS["per_photo_summary"][1]
    n_photos = dfa.shape[1] - 1
    y_max = HIST_Y_MAX or float(dfa.iloc[:, 1:].to_numpy().max()) * 1.05

    gp = new_graph(HIST_TEMPLATE)
    gp.name = "BeadHist"
    gp.lname = f"Histogram {SAMPLE}"      # Origin numbers repeat names (BeadHist1, ...)
    gl = gp[0]
    p0 = gl.add_plot(wa, coly=1, colx=0, type="l")     # photo 1 = 0 h, as a line
    style(p0, START_COLOUR)
    bars = draw_photo(gl, 1)
    gl.axis("x").title = "Equivalent diameter (mm)"
    gl.axis("y").title = "Beads per bin"
    gl.set_xlim(*HIST_X)
    gl.set_ylim(0, y_max)
    # The photo label is a text object named "info". If your template already has one,
    # it is reused as it is (font, size, position); otherwise one is made here.
    try:
        info = gl.label("info")
    except Exception:
        info = None
    if info is None:
        info = gl.add_label("t = 0.0 h")
        info.name = "info"
        if INFO_LABEL_XY:
            lx, ly = (((HIST_X[0] + HIST_X[1]) / 2, y_max * 1.12)
                      if INFO_LABEL_XY == "above" else INFO_LABEL_XY)
            try:                       # LabTalk text-object properties x, y = centre, axis units
                info.set_float("x", lx)
                info.set_float("y", ly)
            except Exception as e:
                print(f"could not place the photo label ({e}); move it by hand or in a template")

    # ========================================================================
    # Section 3: step through the photos, export one PNG each, make a GIF
    # ========================================================================
    os.makedirs(FRAMES, exist_ok=True)
    frame_files = []
    _gif_path = os.path.join(FRAMES, "histogram_timelapse.gif")
    _export = REMAKE_HISTOGRAM_GIF or not os.path.isfile(_gif_path)
    if not _export:
        print(f"histogram GIF already there (set REMAKE_HISTOGRAM_GIF = True to remake it): "
              f"{_gif_path}", flush=True)
    for k in (range(1, n_photos + 1) if _export else [n_photos]):
        row = summ.iloc[k - 1]
        bars = draw_photo(gl, k, old=bars)
        info.text = (f"t = {row['time (h)']:.1f} h   ({row['file']})\n"
                     f"n = {int(row['n beads'])},  median {row['median d_eq (mm)']:.2f} mm,"
                     f"  dried {row['dried (%)']:.0f} %")
        lg = gl.label("Legend")
        if lg is not None:             # legend entries refer to plots 1, 2, 3 (see above)
            lg.text = "\\l(2) wet\n\\l(3) dried (yellow)\n\\l(1) at 0 h"
        if not _export:
            break
        print(f"   frame {k} of {n_photos} ...", end="", flush=True)
        f = gp.save_fig(os.path.join(FRAMES, f"frame_{k:03d}.png"), width=FRAME_WIDTH_PX)
        print(" saved", flush=True)
        frame_files.append(f)
    if _export:
        print(f"{len(frame_files)} PNG frames in {FRAMES}")

    try:                               # join the PNGs into one GIF (needs Pillow)
        if not _export:
            raise StopIteration
        from PIL import Image
        imgs = []
        for f in frame_files:              # "with" closes each PNG again right after reading
            with Image.open(f) as im:
                imgs.append(im.convert("RGB"))
        pal = imgs[len(imgs) // 2].quantize(colors=128)          # one shared palette
        q = [im.quantize(palette=pal, dither=Image.NONE) for im in imgs]
        gif = os.path.join(FRAMES, "histogram_timelapse.gif")
        q[0].save(gif, save_all=True, append_images=q[1:], loop=0,
                  duration=[FRAME_MS] * (len(q) - 1) + [LAST_FRAME_MS])
        print(f"GIF: {gif}")
        took("histogram frames and GIF")
    except StopIteration:
        took("histogram (last photo only)")
    except ImportError:
        print("Pillow not installed: the PNG frames are there, the GIF was not made. "
              "Run  pip -chk pillow  in the Script Window and rerun Section 3.")


# Line colour of each bead = its drying time on the viridis scale (bead_info sheet,
# made in STEP 2, same scale as drying_map.png). Text for the colour key:
_info = SHEETS["bead_info"][1]
COLOUR_OF = dict(zip(_info["bead"], _info["line colour"]))
# The colour scale ends are those of STEP 2 (percentiles of ALL beads' drying times, also
# beads without a line); the colour_bar sheet holds them.
_t = (SHEETS["colour_bar"][1]["drying time (h)"] if "colour_bar" in SHEETS   # scale ends
      else _info["drying time (h)"]).dropna()
_n_grey = int(_info["drying time (h)"].isna().sum())
COLOUR_KEY = (f"line colour = drying time: purple {_t.min():.1f} h (first) to yellow "
              f"{_t.max():.1f} h (last)" + ("; grey = no drying time" if _n_grey else ""))


def nice_step(raw):
    """Round a tick step up to 1, 2, 2.5 or 5 x a power of ten."""
    if raw <= 0:
        return 1.0
    mag = 10 ** np.floor(np.log10(raw))
    return min(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def colour_bar(gl, name, x0, x1, y_bar, height, y_num, y_title):
    """Draw the drying-time colour scale INSIDE the plot, as a horizontal bar of 60 short
    vertical line segments in the viridis colours of the colour_bar sheet (made in STEP 2),
    with tick numbers and a title as text. Positions are in axis units (the callers put it
    in an empty corner of the plot). The bar is ordinary plot lines and labels, so it can be
    moved or restyled by hand. Falls back to the one-line text key if the sheet is missing."""
    if "colour_bar" not in SHEETS:
        return False
    cb = SHEETS["colour_bar"][1]
    n = len(cb)
    xs = x0 + (x1 - x0) * cb["fraction"].to_numpy()
    df = pd.DataFrame({"y": [y_bar - height / 2, y_bar + height / 2]})
    for k, x in enumerate(xs):
        df[f"x{k}"] = [x, x]
    w = book.add_sheet()
    w.name = name
    w.from_df(df)
    for k in range(n):
        p = plot_on(gl, w, coly=0, colx=k + 1, type="l")
        style(p, cb["colour"].iloc[k])
        try:
            p.set_cmd(f"-w {int(COLOUR_BAR_LINE_PT * 500)}")
        except Exception:
            pass
    t_lo, t_hi = float(cb["drying time (h)"].iloc[0]), float(cb["drying time (h)"].iloc[-1])
    step = nice_step((t_hi - t_lo) / 4)                  # about 4-6 tick numbers
    for t in np.arange(np.ceil(t_lo / step) * step, t_hi + 1e-9, step):
        label_above(gl, f"{t:g}", x0 + (x1 - x0) * (t - t_lo) / (t_hi - t_lo), y_num)
    label_above(gl, "Drying time (h)", (x0 + x1) / 2, y_title)
    if _n_grey:                        # own line under the numbers: one long title ran into
        label_above(gl, "grey line = no drying time",          # the y axis in some samples
                    (x0 + x1) / 2, y_num - (y_bar - y_num))
    return True


# ============================================================================
# Section 4: every tracked bead against clock time, + median
# ============================================================================
if RUN_TRACKS:
    wt, dft = SHEETS["tracks_clock"]
    ws, _ = SHEETS["per_photo_summary"]
    gp = new_graph(TRACKS_TEMPLATE)
    gp.name = "BeadTracks"
    gp.lname = f"Tracks {SAMPLE}"
    gl = gp[0]
    for c in range(1, dft.shape[1]):                     # one line per bead
        style(plot_on(gl, wt, coly=c, colx=0, type="l"),
              COLOUR_OF[dft.columns[c]], TRACK_TRANSPARENCY)
    # median of ALL beads in each photo (per_photo_summary), also the beads without a line,
    # so hiding broken lines (ONLY_COMPLETE_TRACKS in script 1) does not move it
    _cols = list(SHEETS["per_photo_summary"][1].columns)
    style(plot_on(gl, ws, coly=_cols.index("median d_eq (mm)"), colx=0, type="y"),
          MEDIAN_COLOUR)
    gl.axis("x").title = "Time (h)"
    gl.axis("y").title = "Equivalent diameter (mm)"
    gl.rescale()
    _tt = dft.iloc[:, 0]
    _ymin, _ymax = float(dft.iloc[:, 1:].min().min()), float(dft.iloc[:, 1:].max().max())
    _pad = 0.05 * (_ymax - _ymin)
    gl.set_ylim(_ymin - _pad, _ymax + _pad)
    # colour bar in the empty lower-left corner (beads are still large there)
    _x0, _xr, _yr = _tt.min(), _tt.max() - _tt.min(), _ymax - _ymin
    if not colour_bar(gl, "colour_bar_tracks", _x0 + 0.04 * _xr, _x0 + 0.34 * _xr,
                      _ymin + 0.17 * _yr, 0.05 * _yr, _ymin + 0.08 * _yr, _ymin + 0.27 * _yr):
        label_above(gl, COLOUR_KEY, (_tt.min() + _tt.max()) / 2, _ymax + 3 * _pad)
    remove_legend(gl)                  # 200+ entries; the colour bar explains the colours
    print(f"BeadTracks: {dft.shape[1] - 1} beads + median")
    took("BeadTracks")


# ============================================================================
# Section 5: each bead aligned to the moment it turned yellow, + median
# ============================================================================
if RUN_ALIGNED:
    wl, dfl = SHEETS["tracks_aligned"]
    wm, _ = SHEETS["aligned_median"]
    gp = new_graph(ALIGNED_TEMPLATE)
    gp.name = "BeadAligned"
    gp.lname = f"Aligned {SAMPLE}"
    gl = gp[0]
    for c in range(0, dfl.shape[1], 2):                  # columns come in X,Y pairs
        bead = dfl.columns[c].split(" t-t_yellow")[0]    # "bead 12 t-t_yellow (h)" -> "bead 12"
        style(plot_on(gl, wl, coly=c + 1, colx=c, type="l"),
              COLOUR_OF[bead], TRACK_TRANSPARENCY)
    # aligned_median: column 0 = time from yellow, column 1 = median d/d0 of all aligned
    # beads (also those without a line)
    style(plot_on(gl, wm, coly=1, colx=0, type="y"), MEDIAN_COLOUR)
    gl.axis("x").title = "Time from turning yellow (h)"
    gl.axis("y").title = "Diameter / own starting diameter"
    gl.rescale()
    _xs = dfl.iloc[:, 0::2].stack()
    _ymin, _ymax = float(dfl.iloc[:, 1::2].min().min()), float(dfl.iloc[:, 1::2].max().max())
    _pad = 0.05 * (_ymax - _ymin)
    gl.set_ylim(_ymin - _pad, _ymax + _pad)
    # colour bar in the empty upper-right corner (beads have shrunk there)
    _x0, _xr, _yr = _xs.min(), _xs.max() - _xs.min(), _ymax - _ymin
    if not colour_bar(gl, "colour_bar_aligned", _x0 + 0.63 * _xr, _x0 + 0.95 * _xr,
                      _ymin + 0.80 * _yr, 0.05 * _yr, _ymin + 0.71 * _yr, _ymin + 0.90 * _yr):
        label_above(gl, COLOUR_KEY, (_xs.min() + _xs.max()) / 2, _ymax + 3 * _pad)
    remove_legend(gl)
    print(f"BeadAligned: {dfl.shape[1] // 2} beads + median")
    took("BeadAligned")

# ============================================================================
# Section 6: time course, one graph per quantity
# ============================================================================
# Shape graphs read the shape_per_photo sheet of bead_size_tables.xlsx; % dried (and the
# optional count) read the Summary sheet of bead_analysis.xlsx. The median diameter per photo
# is not repeated here: BeadTracks shows it.
# Each "perfect circle" line (TimeCircularity) is what a perfectly round bead of the same pixel size would read
# (see the Read me sheet): where a measure follows its reference line, the trend is pixels;
# the gap between them is real shape.
def legend_headroom(gl, df, cols, n_lines):
    """Raise the top of the y axis so the legend (top right) sits in an empty band above
    the highest data point and never covers a line. LEGEND_LINE_FRACTION = height of one
    legend line as a fraction of the plot height (raise it if a legend still touches)."""
    v = df[cols].to_numpy(dtype=float)
    lo, hi = np.nanmin(v), np.nanmax(v)
    rng = (hi - lo) or abs(hi) * 0.01 or 1.0
    band = n_lines * LEGEND_LINE_FRACTION + 0.04          # legend band at the top
    total = rng / (1 - 0.05 - band)                      # 5 % margin below the data
    step = nice_step(total / 8)                          # about 8 major ticks
    y0 = np.floor((lo - 0.05 * total) / step) * step
    y1 = np.ceil((hi + band * total) / step) * step
    try:
        gl.set_ylim(y0, y1, step)
    except Exception:
        try:
            gl.lt_exec(f"layer.y.from = {y0}; layer.y.to = {y1}; layer.y.inc = {step};")
        except Exception as e:
            print(f"could not make room for the legend ({e}); drag it or set the y axis by hand")


def time_graph(name, ytitle, sheet, xname, series, legend):
    """series = [(column, colour, transparency or None, "y" line+symbol or "ref" dashed line)]"""
    ws, df = SHEETS[sheet]
    tx = col(df, xname)
    gp = new_graph(TIME_TEMPLATE)
    gp.name = name
    gp.lname = f"{name} {SAMPLE}"
    gl = gp[0]
    for c, colour, tr, kind in series:
        p = plot_on(gl, ws, coly=col(df, c), colx=tx, type="l" if kind == "ref" else "y")
        style(p, colour, tr)
        if kind == "ref":
            try:                           # LabTalk set: -d line style, -w width (500 = 1 pt)
                p.set_cmd(f"-d {REFERENCE_DASH}")
                p.set_cmd(f"-w {int(REFERENCE_LINE_WIDTH_PT * 500)}")
            except Exception as e:
                print(f"could not style the reference line ({e}); change it in Plot Details")
    gl.axis("x").title = "Time (h)"
    gl.axis("y").title = ytitle
    gl.rescale()
    if legend:
        legend_headroom(gl, df, [c for c, *_ in series], len(legend))
    lg = gl.label("Legend")
    if lg is not None:
        if legend:
            lg.text = "\n".join(f"\\l({i}) {t}" for i, t in legend)
        else:
            lg.remove()
    took(name)


if RUN_TIME_COURSE and "shape_per_photo" in SHEETS:
    time_graph("TimeAspect", "Aspect ratio (major / minor)", "shape_per_photo", "time (h)",
               [("aspect ratio, all beads", ASPECT_COLOUR, None, "y"),
                ("aspect ratio, wet beads", ASPECT_COLOUR, WET_TRANSPARENCY, "y"),
                ("aspect ratio, dried beads", DRY_COLOUR, None, "y")],
               [(1, "all beads"), (2, "wet beads (last still wet: central beads)"),
                (3, "dried beads (first to dry: edge beads)")])
    time_graph("TimeCircularity", "Circularity / solidity", "shape_per_photo", "time (h)",
               [("circularity, all beads", CIRC_COLOUR, None, "y"),
                ("circularity, perfect circle", CIRC_COLOUR, None, "ref"),
                ("solidity, all beads", SOLIDITY_COLOUR, None, "y"),
                ("solidity, perfect circle", SOLIDITY_COLOUR, None, "ref")],
               [(1, "circularity"), (2, "circularity, perfect circle"),
                (3, "solidity"), (4, "solidity, perfect circle")])
elif RUN_TIME_COURSE:
    print("Shape graphs skipped: no shape_per_photo sheet; rerun STEP 2 (bead_size_tables.py)")
if RUN_TIME_COURSE and "Summary" in SHEETS:
    _sm = SHEETS["Summary"][1]
    _tx = [c for c in _sm.columns if str(c).startswith("elapsed_")][0]
    time_graph("TimeDried", "Beads dried (yellow), %", "Summary", _tx,
               [("pct_dried", DRIED_PCT_COLOUR, None, "y")], None)
    if RUN_COUNT:
        time_graph("TimeCount", "Beads detected (quality check)", "Summary", _tx,
                   [("beads_in_dish", COUNT_COLOUR, None, "y")], None)
    _chk = _sm["check"].fillna("").astype(str)
    if (_chk != "").any():
        print(f"photos with a warning (Summary 'check' column): {list(_sm['file'][_chk != ''])}")
elif RUN_TIME_COURSE:
    print("TimeDried skipped: bead_analysis.xlsx not found")


# ============================================================================
# Section 7: drying time vs distance from the dish centre (+ ring medians, Spearman rho)
# ============================================================================
# Drying times are photo times (one photo per hour), so beads with the same drying time
# form rows; they are drawn as they are, see-through so stacked beads look darker.
if RUN_DRYING_DISTANCE and "ring_medians" in SHEETS:
    wp, dpos = SHEETS["drying_position"]
    wr, drings = SHEETS["ring_medians"]
    gp = new_graph(DISTANCE_TEMPLATE)
    gp.name = "DryingVsDistance"
    gp.lname = f"Drying vs distance {SAMPLE}"
    gl = gp[0]
    style(plot_on(gl, wp, coly=col(dpos, "drying time (h)"),
                  colx=col(dpos, "distance from centre (fraction of radius)"), type="s"),
          DISTANCE_POINT_COLOUR, DISTANCE_POINT_TRANSPARENCY)
    style(plot_on(gl, wr, coly=col(drings, "median drying time (h)"),
                  colx=col(drings, "ring centre (fraction of radius)"), type="y"), MEDIAN_COLOUR)
    t = dpos["drying time (h)"]
    _pad = 0.05 * (t.max() - t.min())
    gl.set_xlim(-0.03, 1.03)
    gl.set_ylim(t.min() - _pad, t.max() + _pad)
    gl.axis("x").title = "Distance from dish centre (fraction of radius)"
    gl.axis("y").title = "Drying time (h)"
    lg = gl.label("Legend")
    if lg is not None:
        lg.text = "\\l(1) single bead\n\\l(2) ring median"
    _rm = pd.read_excel(TABLES, sheet_name="Read me", header=None)
    _hit = _rm[_rm.iloc[:, 0] == "Spearman rho, drying time vs distance"]
    if len(_hit):
        label_above(gl, f"Spearman rho = {float(_hit.iloc[0, 1]):.2f}", 0.5, t.max() + 3 * _pad)
    print(f"DryingVsDistance: {len(dpos)} beads + {len(drings)} ring medians")
    took("DryingVsDistance")
elif RUN_DRYING_DISTANCE:
    print("Drying vs distance skipped: rerun bead_size_tables.py to make its sheets")

# ============================================================================
# Section 8: save every graph as an image file (and, if asked, the project)
# ============================================================================
# File names = the graph names (BeadHist.png, BeadTracks.png, ...). The images show the
# graphs exactly as Origin drew them, with your templates; restyle in Origin and rerun to
# update them.
if EXPORT_GRAPHS and GRAPHS_MADE:
    out_dir = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis", "origin_graphs")
    os.makedirs(out_dir, exist_ok=True)
    saved = []
    for gp in GRAPHS_MADE:
        path = os.path.join(out_dir, f"{gp.name}.{EXPORT_TYPE}")
        try:
            if EXPORT_TYPE == "png":
                gp.save_fig(path, width=EXPORT_WIDTH_PX)
            else:
                gp.save_fig(path, type=EXPORT_TYPE)
            saved.append(os.path.basename(path))
        except Exception as e:
            print(f"could not export {gp.name} ({e}); export it by hand (File > Export Graphs)")
    print(f"{len(saved)} graphs saved in {out_dir}: {', '.join(saved)}")
    took("exporting graphs")
if SAVE_PROJECT:
    proj = os.path.join(RESULTS_FOLDER, f"{SAMPLE}_analysis", f"{SAMPLE}.opju")
    try:
        op.save(proj)
        print(f"project saved: {proj}")
    except Exception as e:
        print(f"could not save the project ({e}); use File > Save Project")

print("Done." + ("" if SAVE_PROJECT else
                 " Save the project (File > Save Project) to keep the workbook and graphs."))
