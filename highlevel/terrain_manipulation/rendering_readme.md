# Rendering experiment videos

`render_multiple_sessions.sh` runs `src/utils/render_rgbd_force_mocap_sync_video.py`
for the configured empty, lead, steel, and resin sessions. Each session produces
one MP4 with both RGB/depth cameras, motor torque, timing differences, and mocap
position/orientation.

## Setup on another system

Copy these files, preserving their relative locations:

```text
highlevel/terrain_manipulation/
├── render_multiple_sessions.sh
└── src/utils/render_rgbd_force_mocap_sync_video.py
```

Install Python and the rendering dependencies. For example, with Conda installed:

```bash
conda create -n turtle_render python=3.10 -y
conda activate turtle_render
python -m pip install numpy matplotlib opencv-python-headless
```

No ROS, robot hardware, GPU, or graphical display is required. These commands use
Bash on Linux/macOS; on Windows, use WSL and the SSD path visible inside WSL.

## Run the batch

Connect the SSD and keep the complete session folders, including their metadata.
Run from the directory containing `highlevel`, with the Python environment active:

```bash
DATA_ROOT="/media/parnia/Extreme SSD/density_experiments_backup" \
  bash highlevel/terrain_manipulation/render_multiple_sessions.sh \
  --depth-min-m 0.25 --depth-max-m 1.00
```

On another system, replace `DATA_ROOT` with the directory containing the
`session_*` folders. Always quote paths containing spaces. The wrapper uses
`python3` from the active environment; no machine-specific Python path is needed.

- Edit `EMPTY_SESSIONS`, `LEAD_SESSIONS`, `STEEL_SESSIONS`, and `RESIN_SESSIONS` in
  the shell script to choose which experiments to render.
- The wrapper renders all trials in each session sequentially and stops on error.
- Its default depth range is **0.4–0.7 m**; the example overrides it to **0.25–1.00 m**.
  Both meter bounds require valid depth-scale metadata.
- COM correction defaults to zero. Set `COM_OFFSET_Y_M` alongside `DATA_ROOT` to
  change the body-Y offset in meters.

## Output and resources

The SSD must be writable. By default, each video is saved next to its trial files:

```text
<DATA_ROOT>/<session_name>/<session_name>_sync_mocap_compare.mp4
```

`--compare-output` only adds `_compare` to the filename; it does not change the
video content. Rerunning overwrites videos with the same names. Avoid passing one
shared `--output` filename to the batch: every session would write to that file.

Keep rendering sequentially: the renderer loads all trials of a session into RAM.
The current sessions contain about 4 GiB each; 16 GB RAM or more is a practical
starting point, with additional memory needed for processing. Keep the SSD
connected until the batch finishes and safely eject it afterward.

For Python renderer options:

```bash
python3 highlevel/terrain_manipulation/src/utils/render_rgbd_force_mocap_sync_video.py --help
```
