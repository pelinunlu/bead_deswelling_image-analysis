<h1 align="center">bead_deswelling_image-analysis</h1>

<p align="center">
  <img src="results/3_alg+0.2M Cl_analysis/timelapse.gif" width="49%">
  <img src="results/3_alg+0.2M Cl_analysis/origin_graphs/BeadTracks.png" width="49%">
</p>

<p align="center">
  <img src="results/drying_map_animation/3_alg+0.2M Cl_drying_map_animation.gif" width="800">
</p>

<p align="center">
  <img src="results/3_alg+0.2M Cl_analysis/origin_hist_frames/histogram_timelapse.gif" width="500">
</p>

<h1 align="center">⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂ ⠂⠄⠄⠂☆‧</h1>

<p>
Each folder holds the time-lapse of one Petri dish.<br>
A 5 TL coin (28.0 mm) lies beside the dish as the size scale.
</p>

<h3 align="center"> ────────「  Set-up and imaging  」──────── </h3>
<table align="center">
  <tr><th>Step / setting</th><th>Value</th></tr>
  <tr><td>Lighting</td><td>Bench lighting diffused with white paper</td></tr>
  <tr><td>Camera</td><td>Canon EOS Rebel T2i, fixed above the dish</td></tr>
  <tr><td>Focal length</td><td>55 mm </td></tr>
  <tr><td>Mode</td><td>Manual exposure, no exposure compensation</td></tr>
  <tr><td>Aperture</td><td>f/7.1 (3_alg+0.2M Cl: f/8)</td></tr>
  <tr><td>Shutter speed</td><td>1.3 s (3_alg+0.2M Cl: 1 s)</td></tr>
  <tr><td>ISO</td><td>200</td></tr>
  <tr><td>White balance</td><td>Auto</td></tr>
  <tr><td>Flash</td><td>Off</td></tr>
  <tr><td>Image size</td><td>5184 × 3456 px, JPEG</td></tr>
  <tr><td>Interval</td><td>60.4 min (median)</td></tr>
</table>

<h3 align="center"> ────────「 Image processing 」────────</h3>
<table align="center">
  <tr><th>Step / setting</th><th>Value</th></tr>
  <tr><td>Segmentation model</td><td><a href="https://github.com/MouseLand/cellpose">Cellpose-SAM</a> (cpsam_v2), pre-trained, no retraining [1]</td></tr>
  <tr><td>Hardware</td><td>NVIDIA GeForce RTX 3050, PyTorch with CUDA</td></tr>
  <tr><td>Cellpose input scale</td><td>0.4 of full resolution (beads ≈ 20–60 px)</td></tr>
  <tr><td>Default thresholds</td><td>flow 0.4, cell probability 0.0</td></tr>
  <tr><td>2_alg+0.2M NO3</td><td>scale 0.3, flow 0.8, cell probability −2.0</td></tr>
  <tr><td>2.5_ alg+0.2M NO3</td><td>scale 0.3, flow 1.0, cell probability −3.0</td></tr>
  <tr><td>Length calibration</td><td>Circular Hough transform on the coin</td></tr>
  <tr><td>Size and shape measurement</td><td><a href="https://scikit-image.org">scikit-image</a>, on the full-resolution images, converted to mm [2]</td></tr>
  <tr><td>Software</td><td>Python 3.11, scripts in this repository</td></tr>
</table>

<h1 align="center">⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂⠁⠁⠂⠄⠄⠂ ⠂⠄⠄⠂☆‧</h1>

<p align="center">
  <img src="results/comparison_timelapse.gif" width="800">
</p>

<p align="center">
  <img src="results/comparison_histogram.gif" width="800">
</p>


<h3 align="center"> ────────「 Software and references 」────────</h3>
<p>
Bead segmentation uses Cellpose-SAM by the MouseLand lab (HHMI Janelia), and size and shape measurement uses scikit-image. Both are installed with pip; none of their code or model weights are included in this repository.
</p>
<p>
[1] Pachitariu, M., Rariden, M. &amp; Stringer, C. (2025). Cellpose-SAM: superhuman generalization for cellular segmentation. <i>bioRxiv</i>. <a href="https://doi.org/10.1101/2025.04.28.651001">doi:10.1101/2025.04.28.651001</a><br>
Code: <a href="https://github.com/MouseLand/cellpose">github.com/MouseLand/cellpose</a>
</p>
<p>
[2] van der Walt, S., Schönberger, J. L., Nunez-Iglesias, J., Boulogne, F., Warner, J. D., Yager, N., Gouillart, E. &amp; Yu, T. (2014). scikit-image: image processing in Python. <i>PeerJ</i>, 2, e453. <a href="https://doi.org/10.7717/peerj.453">doi:10.7717/peerj.453</a><br>
Code: <a href="https://github.com/scikit-image/scikit-image">github.com/scikit-image/scikit-image</a>
</p>
