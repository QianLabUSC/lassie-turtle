#!/usr/bin/env python3
"""Extract full-resolution grayscale frames and overlapping PNG pairs for PIVlab.

Example:
    python3 extract_video_pivlab_pairs.py /path/to/experiment.avi --start-seconds 28

Outputs default to a new folder beside the source video, so an SSD source keeps
all image data on the SSD. Pair i contains extracted frames i (A) and i+1 (B).
Times are calculated from the video's reported constant frame rate; use the
camera's acquisition timing instead if the AVI playback rate differs from it.
Requires OpenCV (cv2). No ROS or camera hardware is needed.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import time
from pathlib import Path

import cv2


def extract_pairs(video: Path, output: Path, start_seconds: float) -> dict:
    """Stream the video into a fresh output directory without buffering it all."""
    video = video.expanduser().resolve()
    output = output.expanduser().resolve()
    if not math.isfinite(start_seconds) or start_seconds < 0:
        raise ValueError("start_seconds must be finite and nonnegative")
    if not video.is_file():
        raise FileNotFoundError(video)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output}")
    if not output.parent.is_dir():
        raise FileNotFoundError(f"Output parent does not exist: {output.parent}")

    cap = cv2.VideoCapture(str(video))
    try:
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {video}")
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not math.isfinite(fps) or fps <= 0 or total_frames <= 0:
            raise ValueError("Video must report a valid frame rate and frame count")
        # Frame zero is at t=0. Retain the first frame at or after the cutoff.
        first_frame = math.ceil(start_seconds * fps - 1e-9)
        expected_frames = total_frames - first_frame
        if expected_frames < 2:
            raise ValueError("Fewer than two frames remain after the start time")
        # Conservative allowance for three full copies plus PNG/filesystem overhead.
        required_bytes = expected_frames * width * height * 3 + (1 << 30)
        if shutil.disk_usage(output.parent).free < required_bytes:
            raise OSError(f"Allow at least {required_bytes / 1e9:.1f} GB free on output disk")

        print(f"Source: {video}\nOutput: {output}", flush=True)
        print(
            f"{width}x{height}, {fps:g} fps; first source frame {first_frame} "
            f"at {first_frame / fps:.9f} s; expecting {expected_frames} frames "
            f"and {expected_frames - 1} pairs.",
            flush=True,
        )
        # Decode forward to avoid imprecise keyframe-based seeking.
        for source_index in range(first_frame):
            if not cap.grab():
                raise RuntimeError(f"Video ended before cutoff at frame {source_index}")

        output.mkdir()
        frames_dir = output / "frames"
        pairs_dir = output / "pivlab_pairs_stride_1"
        frames_dir.mkdir()
        pairs_dir.mkdir()
        digits = max(4, len(str(expected_frames - 1)))
        metadata = {
            "status": "in_progress",
            "source_video": str(video),
            "output_directory": str(output),
            "requested_start_seconds": start_seconds,
            "fps": fps,
            "dt_s": 1.0 / fps,
            "timing_basis": "source frame index / reported constant video fps",
            "source_frame_count": total_frames,
            "first_source_frame_index": first_frame,
            "first_frame_time_s": first_frame / fps,
            "width": width,
            "height": height,
            "image_format": "8-bit grayscale PNG",
            "pair_stride": 1,
        }
        manifest = output / "extraction_metadata.json"
        manifest.write_text(json.dumps(metadata, indent=2) + "\n")
        count = 0
        previous_png = None
        started = time.monotonic()
        with (output / "frame_summary.csv").open("w", newline="") as frame_file, (
            output / "consecutive_pair_summary.csv"
        ).open("w", newline="") as pair_file:
            frames = csv.writer(frame_file)
            pairs = csv.writer(pair_file)
            frames.writerow([
                "frame_index", "source_frame_index", "frame_time_s",
                "time_from_requested_start_s", "gray_image",
            ])
            pairs.writerow([
                "pair_index", "frame_a_index", "frame_b_index",
                "source_frame_a_index", "source_frame_b_index",
                "frame_a_time_s", "frame_b_time_s", "dt_s",
                "gray_image_a", "gray_image_b",
            ])
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                source_index = first_frame + count
                timestamp = source_index / fps
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                ok, encoded = cv2.imencode(
                    ".png", gray, [cv2.IMWRITE_PNG_COMPRESSION, 3]
                )
                if not ok:
                    raise RuntimeError(f"PNG encoding failed at frame {source_index}")
                png = encoded.tobytes()
                frame_path = frames_dir / f"frame_{count:0{digits}d}_gray.png"
                frame_path.write_bytes(png)
                frames.writerow([
                    count, source_index, f"{timestamp:.12f}",
                    f"{timestamp - start_seconds:.12f}", str(frame_path),
                ])
                if previous_png is not None:
                    pair_index = count - 1
                    path_a = pairs_dir / f"pair_{pair_index:0{digits}d}_A.png"
                    path_b = pairs_dir / f"pair_{pair_index:0{digits}d}_B.png"
                    # Real files also work on exFAT, which cannot use hard links.
                    path_a.write_bytes(previous_png)
                    path_b.write_bytes(png)
                    pairs.writerow([
                        pair_index, count - 1, count, source_index - 1, source_index,
                        f"{(source_index - 1) / fps:.12f}", f"{timestamp:.12f}",
                        f"{1 / fps:.12f}", str(path_a), str(path_b),
                    ])
                previous_png = png
                count += 1
                if count % 100 == 0:
                    elapsed = time.monotonic() - started
                    print(
                        f"Saved {count}/{expected_frames} frames, {count - 1} pairs "
                        f"({elapsed:.0f} s elapsed)", flush=True,
                    )

        if count != expected_frames:
            raise RuntimeError(
                f"Decoded {count} frames, expected {expected_frames}. "
                f"Output is incomplete; inspect {output} before using it."
            )
        metadata.update({
            "status": "complete",
            "extracted_frame_count": count,
            "pair_count": count - 1,
            "last_source_frame_index": first_frame + count - 1,
            "last_frame_time_s": (first_frame + count - 1) / fps,
        })
        manifest.write_text(json.dumps(metadata, indent=2) + "\n")
        print(f"Complete: {count} frames and {count - 1} pairs in {output}", flush=True)
        return metadata
    finally:
        cap.release()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="Input video, e.g. an AVI on the SSD")
    parser.add_argument("--start-seconds", type=float, default=28.0)
    parser.add_argument(
        "--output-dir", type=Path,
        help="New output folder (default: beside the input video)",
    )
    args = parser.parse_args()
    video = args.video.expanduser().resolve()
    output = args.output_dir or video.parent / (
        f"{video.stem}_pivlab_from_{args.start_seconds:g}s"
    )
    extract_pairs(video, output, args.start_seconds)


if __name__ == "__main__":
    main()
