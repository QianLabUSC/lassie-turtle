#!/usr/bin/env python3
"""Assemble exported PIVlab plots into an MP4 or uncompressed RGB AVI.

Example:
    python3 create_pivlab_output_movie.py /path/to/out --fps 20
    python3 create_pivlab_output_movie.py /path/to/out --fps 20 --uncompressed

Requires OpenCV, NumPy and Pillow. Preserves numeric frame order and pads varying
image sizes without resizing. Streams images one at a time; output defaults to the input
directory, including when that directory is on an external SSD. FPS controls
playback speed only; it does not change the PIV analysis timestep.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import shutil

import cv2
import numpy as np
from PIL import Image


def natural_key(path: Path):
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", path.name)]


def padded_frame(path: Path, size: tuple[int, int]):
    frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError(f"Cannot read {path}")
    height, width = frame.shape[:2]
    if width > size[0] or height > size[1]:
        raise ValueError(f"Image dimensions changed during export: {path}")
    return cv2.copyMakeBorder(frame, 0, size[1] - height, 0, size[0] - width,
                              cv2.BORDER_CONSTANT, value=(255, 255, 255))


def create_movie(input_dir: Path, output: Path, fps: float, pattern: str,
                 uncompressed: bool = False) -> int:
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("Playback fps must be finite and positive")
    if not input_dir.is_dir():
        raise NotADirectoryError(input_dir)
    files = sorted((p for p in input_dir.glob(pattern) if p.is_file()), key=natural_key)
    if not files:
        raise ValueError(f"No images matching {pattern!r} in {input_dir}")
    extension = ".avi" if uncompressed else ".mp4"
    if output.suffix.lower() != extension:
        raise ValueError(f"Output filename must end in {extension}")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite: {output}")
    if not output.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {output.parent}")
    partial = output.with_name(output.stem + ".partial" + extension)
    if partial.exists():
        raise FileExistsError(f"An unfinished export already exists: {partial}")

    width = height = 0
    for path in files:
        with Image.open(path) as image:
            if uncompressed and image.mode not in ("RGB", "L"):
                raise ValueError(f"Exact RGB export requires 8-bit RGB/grayscale input: {path} ({image.mode})")
            width, height = max(width, image.width), max(height, image.height)
    # OpenCV's video backend expects even dimensions; preserve every image pixel.
    size = (width + width % 2, height + height % 2)
    if uncompressed:
        required = int(len(files) * size[0] * size[1] * 4 * 1.01) + 10_000_000
        if shutil.disk_usage(output.parent).free < required:
            raise OSError(f"Uncompressed export needs approximately {required / 1e9:.1f} GB free")
    codec = "RGBA" if uncompressed else "mp4v"
    writer = cv2.VideoWriter(str(partial), cv2.CAP_FFMPEG,
                             cv2.VideoWriter_fourcc(*codec), fps, size)
    if not writer.isOpened():
        writer.release()
        raise RuntimeError(f"OpenCV could not open the {codec} writer/output file")
    print(f"Input: {input_dir}\nOutput: {output}", flush=True)
    print(f"{len(files)} images, {fps:g} fps, {len(files) / fps:.2f} seconds; video {size[0]}x{size[1]}", flush=True)
    try:
        for index, path in enumerate(files):
            frame = padded_frame(path, size)
            writer.write(frame)
            if (index + 1) % 100 == 0:
                print(f"Encoded {index + 1}/{len(files)} images", flush=True)
    finally:
        writer.release()

    # Decode the whole result to detect truncated writes before naming it final.
    reader = cv2.VideoCapture(str(partial))
    decoded = 0
    print("Verifying video" + (" against original image pixels..." if uncompressed else "..."), flush=True)
    try:
        while True:
            ok, frame = reader.read()
            if not ok:
                break
            if frame.shape[:2] != (size[1], size[0]):
                raise RuntimeError("Encoded video dimensions do not match the input")
            if decoded >= len(files):
                raise RuntimeError("Video contains extra frames")
            if uncompressed and not np.array_equal(frame, padded_frame(files[decoded], size)):
                raise RuntimeError(f"Pixel verification failed for {files[decoded]}; retained {partial}")
            decoded += 1
            if decoded % 100 == 0:
                print(f"Verified {decoded}/{len(files)} frames", flush=True)
    finally:
        reader.release()
    if decoded != len(files):
        raise RuntimeError(f"Video verification failed: decoded {decoded}/{len(files)} frames; retained {partial}")
    partial.rename(output)
    print(f"Verified all {decoded} frames. Saved {output.stat().st_size / 1e6:.1f} MB.", flush=True)
    return decoded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="Folder containing exported PIVlab plots")
    parser.add_argument("--fps", type=float, default=20.0, help="Playback fps (default: 20)")
    parser.add_argument("--pattern", default="PIVlab_out_*.png", help="Input image glob")
    parser.add_argument("--uncompressed", action="store_true",
                        help="Write uncompressed RGB AVI and verify every original pixel (large file)")
    parser.add_argument("--output", type=Path, help="Video path; defaults to an MP4 or uncompressed AVI in INPUT_DIR")
    args = parser.parse_args()
    input_dir = args.input_dir.expanduser().resolve()
    filename = "pivlab_output_uncompressed.avi" if args.uncompressed else "pivlab_output_movie.mp4"
    output = (args.output or input_dir / filename).expanduser().resolve()
    create_movie(input_dir, output, args.fps, args.pattern, args.uncompressed)


if __name__ == "__main__":
    main()
