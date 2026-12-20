#!/usr/bin/env python3
"""Run side-view PIV trajectory trials without cameras or NumPy data files.

Publishes the configured trajectory and waits for /trajectory_complete plus
DWELL_TIME_S. Saves only trial/session JSON metadata; image, robot-state, and
mocap samples are not collected. Height and inclination are metadata only.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import signal
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, Float64MultiArray

SESSION_ROOT = Path(__file__).resolve().parents[2] / "data"
DEFAULT_TIMEZONE = os.environ.get("TERRAIN_TIMEZONE", "Etc/GMT+8")
TRIAL_COUNT = 7
HEIGHT_CM = -1
# Dwell duration after /trajectory_complete before starting the next trial.
DWELL_TIME_S = 3.0
MOCAP_INCLINE_DEG = 0.0

TRAJ_SPEED_RAD_S = 2.0
SWEEPING_START_OFFSET_DEG = -65.0
SWEEPING_START_OFFSET_RAD = math.radians(SWEEPING_START_OFFSET_DEG)


FIXED_TRAJECTORY = [
    0.0,
    -0.53 + SWEEPING_START_OFFSET_RAD,
    TRAJ_SPEED_RAD_S,
    0.0,
    0.1 + SWEEPING_START_OFFSET_RAD,
    TRAJ_SPEED_RAD_S,
    -0.785 - math.radians(10),
    0.1 + SWEEPING_START_OFFSET_RAD,
    TRAJ_SPEED_RAD_S,
    -0.785 - math.radians(10),
    -0.53 + SWEEPING_START_OFFSET_RAD,
    TRAJ_SPEED_RAD_S,
    -0.785 - math.radians(10),
    -1.315 + SWEEPING_START_OFFSET_RAD - math.radians(10),
    TRAJ_SPEED_RAD_S,
    0.0,
    -1.315 + SWEEPING_START_OFFSET_RAD - math.radians(10),
    TRAJ_SPEED_RAD_S,
    0.0,
    -0.53 + SWEEPING_START_OFFSET_RAD,
    TRAJ_SPEED_RAD_S,
]

# FIXED_TRAJECTORY = [
#     0.0,
#     -0.53 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
#     0.0,
#     -1.315 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
#     -0.785,
#     -1.315 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
#     -0.785,
#     0 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
#     -0.785,
#     0 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
#     0.0,
#     0 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
#     0.0,
#     0 + SWEEPING_START_OFFSET_RAD,
#     TRAJ_SPEED_RAD_S,
# ]

TRAJECTORY_POINTS = list(FIXED_TRAJECTORY)


def _resolve_now(timezone_name: Optional[str]) -> datetime:
    """Return an aware datetime using the requested timezone, falling back to local time."""
    if timezone_name:
        try:
            from zoneinfo import ZoneInfo  # Python 3.9+
        except ModuleNotFoundError:  # pragma: no cover - Python 3.8 fallback
            try:
                from backports.zoneinfo import ZoneInfo  # type: ignore
            except ModuleNotFoundError:
                ZoneInfo = None  # type: ignore
        if ZoneInfo is not None:
            try:
                return datetime.now(ZoneInfo(timezone_name))
            except Exception:
                pass  # fall through to local time
    now = datetime.now()
    if now.tzinfo is None:
        return now.astimezone()
    return now



def _format_height_cm_label(height_cm: float) -> str:
    label = f"{float(height_cm):g}"
    return label.replace("-", "minus").replace(".", "p")



def ensure_session_dir(run_time: datetime, height_cm: float) -> Path:
    SESSION_ROOT.mkdir(parents=True, exist_ok=True)
    timestamp = run_time.strftime("%Y%m%d_%H%M%S")
    height_label = _format_height_cm_label(height_cm)
    session_dir = SESSION_ROOT / f"session_{timestamp}_height_{height_label}cm"
    session_dir.mkdir(parents=True, exist_ok=False)
    return session_dir



def bind_signal(sig: int, handler) -> None:
    try:
        signal.signal(sig, handler)
    except ValueError:
        # Signals are not available on all platforms (e.g., Windows), so ignore failure.
        pass



def _build_gui_message(start_flag: float) -> Float64MultiArray:
    msg = Float64MultiArray()
    msg.data = [float(start_flag), 0.0]
    return msg



class ControlNodePIV(Node):
    def __init__(self) -> None:
        super().__init__("control_node_piv_sideview")
        self.stop_publisher = self.create_publisher(Float64MultiArray, "/Gui_information", 10)
        self.trajectory_publisher = self.create_publisher(Float64MultiArray, "/trajectory_points", 10)
        self.create_subscription(Bool, "/trajectory_complete", self._traj_complete_cb, 10)
        self._traj_complete = False

    def _traj_complete_cb(self, msg: Bool) -> None:
        self._traj_complete = bool(msg.data)

    def start_trial(self) -> None:
        self._traj_complete = False
        msg = Float64MultiArray()
        msg.data = list(TRAJECTORY_POINTS)
        self.trajectory_publisher.publish(msg)

    def is_traj_complete(self) -> bool:
        return self._traj_complete

    def stop(self) -> None:
        # start_flag=0 makes the controller put the right motors in ODrive IDLE.
        # Keep ROS alive briefly so the final release request can be delivered.
        msg = _build_gui_message(start_flag=0.0)
        deadline = time.monotonic() + 0.5
        while rclpy.ok() and time.monotonic() < deadline:
            self.stop_publisher.publish(msg)
            rclpy.spin_once(self, timeout_sec=0.05)
        print("Motor release requested (right adduction and sweeping idle).")


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Run side-view PIV trials without cameras or .npy output.")
    ap.add_argument("--trials", type=int, default=TRIAL_COUNT, help="Number of trajectory trials to run.")
    ap.add_argument(
        "--height-cm", type=float, default=HEIGHT_CM,
        help="Physically set height in cm; used for run naming and metadata only.",
    )
    ap.add_argument(
        "--incline-deg", type=float, default=MOCAP_INCLINE_DEG,
        help="Inclination in degrees, recorded in metadata only; no mocap is collected.",
    )
    args = ap.parse_args()
    if args.trials < 1:
        ap.error("--trials must be at least 1")
    return args


def main() -> int:
    args = parse_args()
    session_start_time = _resolve_now(DEFAULT_TIMEZONE)
    session_dir = ensure_session_dir(session_start_time, height_cm=float(args.height_cm))
    print(f"Session directory: {session_dir}")
    print("Side-view PIV: no camera capture, telemetry recording, or .npy output.")
    print("Each trial waits for /trajectory_complete, then the configured dwell (CTRL+C to abort).")

    rclpy.init()
    node = ControlNodePIV()
    stop_requested = threading.Event()
    trials_completed = 0
    trial_durations = []

    def request_stop(*_args) -> None:
        stop_requested.set()

    try:
        input("Press Enter to start the fixed trajectory run...")
        bind_signal(signal.SIGINT, request_stop)
        bind_signal(signal.SIGTERM, request_stop)

        for trial_idx in range(args.trials):
            if stop_requested.is_set() or not rclpy.ok():
                break
            start_time = _resolve_now(DEFAULT_TIMEZONE)
            run_start = time.monotonic()
            print(f"Starting trial {trial_idx + 1}/{args.trials}...")
            node.start_trial()
            traj_complete_time_s = None
            completed = False

            while not stop_requested.is_set() and rclpy.ok():
                rclpy.spin_once(node, timeout_sec=0.05)
                elapsed = time.monotonic() - run_start
                if node.is_traj_complete():
                    if traj_complete_time_s is None:
                        traj_complete_time_s = elapsed
                        print(f"Trajectory complete; dwelling for {DWELL_TIME_S:.2f} second(s)...")
                    if elapsed - traj_complete_time_s >= DWELL_TIME_S:
                        completed = True
                        break

            stop_time = _resolve_now(DEFAULT_TIMEZONE)
            duration = time.monotonic() - run_start
            metadata = {
                "start_time": start_time.isoformat(),
                "stop_time": stop_time.isoformat(),
                "duration_sec": duration,
                "dwell_time_sec": DWELL_TIME_S,
                "height_cm": float(args.height_cm),
                "mocap_incline_deg": float(args.incline_deg),
                "mocap_enabled": False,
                "camera_capture_enabled": False,
                "npy_saved": False,
                "trajectory_points": list(TRAJECTORY_POINTS),
                "traj_complete_time_sec": traj_complete_time_s,
                "completed": completed,
            }
            with open(session_dir / f"trial_{trial_idx + 1}_metadata.json", "w", encoding="utf-8") as fh:
                json.dump(metadata, fh, indent=2)
            if completed:
                trials_completed += 1
                trial_durations.append(duration)
    except KeyboardInterrupt:
        stop_requested.set()
    finally:
        # Release motor control even when a trial or the initial prompt is interrupted.
        try:
            if rclpy.ok():
                node.stop()
            else:
                print("ROS is already shut down; motor release could not be requested.")
        finally:
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()

        session_stop_time = _resolve_now(DEFAULT_TIMEZONE)
        duration_sec = (session_stop_time - session_start_time).total_seconds()
        metadata = {
            "start_time": session_start_time.isoformat(),
            "stop_time": session_stop_time.isoformat(),
            "duration_sec": duration_sec,
            "trials_planned": args.trials,
            "trials_completed": trials_completed,
            "trial_duration_sec": sum(trial_durations) / len(trial_durations) if trial_durations else 0.0,
            "dwell_time_sec": DWELL_TIME_S,
            "height_cm": float(args.height_cm),
            "mocap_incline_deg": float(args.incline_deg),
            "mocap_enabled": False,
            "camera_capture_enabled": False,
            "npy_saved": False,
        }
        with open(session_dir / "metadata.json", "w", encoding="utf-8") as fh:
            json.dump(metadata, fh, indent=2)
        print(f"Completed {trials_completed} trial(s) in {duration_sec:.1f} seconds.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
