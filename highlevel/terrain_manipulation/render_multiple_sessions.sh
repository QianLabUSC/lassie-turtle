#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Read sessions from the SSD; rendered MP4s are saved inside each session folder.
# Override DATA_ROOT at runtime if the drive is mounted elsewhere.
DATA_ROOT="${DATA_ROOT:-/media/parnia/Extreme SSD/density_experiments_backup}"

# For recollected sessions, keep COM correction off by default.
# Override at runtime if needed, e.g.:
#   COM_OFFSET_Y_M=-0.00375 bash render_multiple_sessions.sh
COM_OFFSET_Y_M="${COM_OFFSET_Y_M:-0.0}"

EMPTY_SESSIONS=(
  "$DATA_ROOT/session_20260313_111621"
  "$DATA_ROOT/session_20260313_112741"
  "$DATA_ROOT/session_20260313_125836"
  "$DATA_ROOT/session_20260313_121725"
  "$DATA_ROOT/session_20260313_123622"
)

RESIN_SESSIONS=(
  "$DATA_ROOT/session_20260319_142653"
  "$DATA_ROOT/session_20260319_145057"
  "$DATA_ROOT/session_20260319_145447"
  "$DATA_ROOT/session_20260319_145955"
  "$DATA_ROOT/session_20260319_151418"
  "$DATA_ROOT/session_20260319_151845"
  "$DATA_ROOT/session_20260319_152329"
)

LEAD_SESSIONS=(
  "$DATA_ROOT/session_20260314_114731"
  "$DATA_ROOT/session_20260314_115216"
  "$DATA_ROOT/session_20260314_115730"
  "$DATA_ROOT/session_20260314_120728"
  "$DATA_ROOT/session_20260314_121349"
  "$DATA_ROOT/session_20260314_121907"
)

STEEL_SESSIONS=(
  "$DATA_ROOT/session_20260319_134621"
  "$DATA_ROOT/session_20260319_135104"
  "$DATA_ROOT/session_20260319_140118"
  "$DATA_ROOT/session_20260319_140705"
  "$DATA_ROOT/session_20260319_141232"
  "$DATA_ROOT/session_20260319_141641"
)

# Default MPLCONFIGDIR avoids matplotlib cache permission issues.
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp}"

for session_dir in "${EMPTY_SESSIONS[@]}"; do
  echo "Rendering empty: ${session_dir}"
  python3 "$SCRIPT_DIR/src/utils/render_rgbd_force_mocap_sync_video.py" \
    "$session_dir" \
    --mode experiment \
    --half-sphere empty \
    --com-offset-y-m "$COM_OFFSET_Y_M" \
    --depth-min-m 0.4 --depth-max-m 0.7 \
    --compare-output \
    "$@"
done

for session_dir in "${LEAD_SESSIONS[@]}"; do
  echo "Rendering lead: ${session_dir}"
  python3 "$SCRIPT_DIR/src/utils/render_rgbd_force_mocap_sync_video.py" \
    "$session_dir" \
    --mode experiment \
    --half-sphere lead \
    --com-offset-y-m "$COM_OFFSET_Y_M" \
    --depth-min-m 0.4 --depth-max-m 0.7 \
    --compare-output \
    "$@"
done

for session_dir in "${STEEL_SESSIONS[@]}"; do
  echo "Rendering steel: ${session_dir}"
  python3 "$SCRIPT_DIR/src/utils/render_rgbd_force_mocap_sync_video.py" \
    "$session_dir" \
    --mode experiment \
    --half-sphere steel \
    --com-offset-y-m "$COM_OFFSET_Y_M" \
    --depth-min-m 0.4 --depth-max-m 0.7 \
    --compare-output \
    "$@"
done

for session_dir in "${RESIN_SESSIONS[@]}"; do
  echo "Rendering resin: ${session_dir}"
  python3 "$SCRIPT_DIR/src/utils/render_rgbd_force_mocap_sync_video.py" \
    "$session_dir" \
    --mode experiment \
    --half-sphere resin \
    --com-offset-y-m "$COM_OFFSET_Y_M" \
    --depth-min-m 0.4 --depth-max-m 0.7 \
    --compare-output \
    "$@"
done
