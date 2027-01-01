# bead_deswelling_image-analysis

Each folder holds the time-lapse of one Petri dish.<br>
A 5 TL coin (28.0 mm) lies beside the dish as the size scale.
</p>

<h3 align="center">Sample preparation and imaging</h3>
<table align="center">
  <tr><th align="center">Step / setting</th><th align="center">Value</th></tr>
  <tr><td align="center">Bead transfer</td><td align="center">Sieved out of the distilled-water bath, drained 1 min, packed in a tight single layer in a Petri dish</td></tr>
  <tr><td align="center">Drying</td><td align="center">Room temperature, open bench, until all beads dried (35.7–50.2 h)</td></tr>
  <tr><td align="center">Lighting</td><td align="center">Bench lighting diffused with white paper</td></tr>
  <tr><td align="center">Camera</td><td align="center">Canon EOS Rebel T2i, fixed above the dish</td></tr>
  <tr><td align="center">Focal length</td><td align="center">55 mm (lens model not recorded)</td></tr>
  <tr><td align="center">Mode</td><td align="center">Manual exposure, no exposure compensation</td></tr>
  <tr><td align="center">Aperture</td><td align="center">f/7.1 (3_alg+0.2M Cl: f/8)</td></tr>
  <tr><td align="center">Shutter speed</td><td align="center">1.3 s (3_alg+0.2M Cl: 1 s)</td></tr>
  <tr><td align="center">ISO</td><td align="center">200</td></tr>
  <tr><td align="center">White balance</td><td align="center">Auto</td></tr>
  <tr><td align="center">Flash</td><td align="center">Off</td></tr>
  <tr><td align="center">Image size</td><td align="center">5184 × 3456 px, JPEG</td></tr>
  <tr><td align="center">Interval</td><td align="center">60.4 min (median)</td></tr>
</table>

<h3 align="center">Image processing</h3>
<table align="center">
  <tr><th align="center">Step / setting</th><th align="center">Value</th></tr>
  <tr><td align="center">Segmentation model</td><td align="center"><a href="https://github.com/MouseLand/cellpose">Cellpose-SAM</a> (cpsam_v2), pre-trained, no retraining [1]</td></tr>
  <tr><td align="center">Hardware</td><td align="center">NVIDIA GeForce RTX 3050, PyTorch with CUDA</td></tr>
  <tr><td align="center">Cellpose input scale</td><td align="center">0.4 of full resolution (beads ≈ 20–60 px)</td></tr>
  <tr><td align="center">Default thresholds</td><td align="center">flow 0.4, cell probability 0.0</td></tr>
  <tr><td align="center">2_alg+0.2M NO3</td><td align="center">scale 0.3, flow 0.8, cell probability −2.0</td></tr>
  <tr><td align="center">2.5_ alg+0.2M NO3</td><td align="center">scale 0.3, flow 1.0, cell probability −3.0</td></tr>
  <tr><td align="center">Length calibration</td><td align="center">Circular Hough transform on the coin</td></tr>
  <tr><td align="center">Size and shape measurement</td><td align="center">scikit-image, on the full-resolution images, converted to mm</td></tr>
  <tr><td align="center">Software</td><td align="center">Python 3.11, scripts in this repository</td></tr>
</table>

<p align="center">
  <img src="results/3_alg+0.2M Cl_analysis/timelapse.gif" width="49%">
  <img src="results/3_alg+0.2M Cl_analysis/origin_graphs/BeadTracks.png" width="49%">
</p>

<p align="center">
  <img src="results/3_alg+0.2M Cl_analysis/drying_map.png" width="800">
</p>

<p align="center">
  <img src="results/3_alg+0.2M Cl_analysis/origin_hist_frames/histogram_timelapse.gif" width="500">
</p>

<h1 align="center">⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂ ⠂⠄⠄⠂☆‧</h1>

<p align="center">
  <img src="results/comparison_timelapse.gif" width="800">
</p>

<p align="center">
  <img src="results/comparison_histogram.gif" width="800">
</p>

<h1 align="center">⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂ ⠂⠄⠄⠂☆‧</h1>
<h3 align="center">Software and references</h3>
<p align="center">
Bead segmentation uses Cellpose-SAM by the MouseLand lab (HHMI Janelia), installed with pip.<br>
None of its code or model weights are included in this repository.
</p>
<p align="center">
[1] Pachitariu, M., Rariden, M. &amp; Stringer, C. (2025). Cellpose-SAM: superhuman generalization for cellular segmentation. <i>bioRxiv</i>. <a href="https://doi.org/10.1101/2025.04.28.651001">doi:10.1101/2025.04.28.651001</a><br>
Code: <a href="https://github.com/MouseLand/cellpose">github.com/MouseLand/cellpose</a>
</p>
