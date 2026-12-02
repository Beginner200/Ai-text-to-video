#!/usr/bin/env python3
"""Create a short, procedural 2D story animation using Pillow + FFmpeg.

Input: video/story.txt (blank-line-separated scenes) or video/scenes.json.
Output: output/story-video.mp4
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 960, 540, 24
DEFAULT_DURATION = 4


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def read_scenes():
    json_path = Path("video/scenes.json")
    story_path = Path("video/story.txt")
    if json_path.exists():
        data = json.loads(json_path.read_text(encoding="utf-8"))
        scenes = data.get("scenes", [])
        if scenes:
            return scenes
    story = story_path.read_text(encoding="utf-8").strip()
    paragraphs = [p.strip() for p in story.split("\n\n") if p.strip()]
    return [{"text": p, "duration": DEFAULT_DURATION} for p in paragraphs]


def wrap_text(text, max_chars=42):
    return textwrap.wrap(str(text), width=max_chars, break_long_words=True)


def draw_scene(frame_index, scene_index, scene, scene_frames):
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = image.load()
    # Twilight gradient, subtly shifting with scene number.
    for y in range(HEIGHT):
        t = y / HEIGHT
        top = (16 + scene_index * 8, 30 + scene_index * 5, 72 + scene_index * 3)
        bottom = (105, 55 + scene_index * 7, 105)
        color = tuple(int(top[c] * (1 - t) + bottom[c] * t) for c in range(3))
        for x in range(WIDTH):
            pixels[x, y] = color

    draw = ImageDraw.Draw(image)
    # Stars
    for i in range(70):
        x = (i * 137 + scene_index * 83) % WIDTH
        y = (i * 71 + scene_index * 31) % 260
        radius = 1 + (i % 3 == 0)
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(225, 231, 255))

    # Moon
    draw.ellipse((760, 58, 840, 138), fill=(245, 231, 190))
    draw.ellipse((778, 45, 858, 125), fill=(25, 35, 78))

    # Layered hills
    draw.polygon([(0, 330), (150, 210), (300, 350), (470, 230), (680, 365), (830, 245), (960, 340), (960, 540), (0, 540)], fill=(43, 57, 105))
    draw.polygon([(0, 405), (190, 310), (370, 420), (600, 300), (790, 420), (960, 320), (960, 540), (0, 540)], fill=(24, 40, 73))
    draw.rectangle((0, 440, WIDTH, HEIGHT), fill=(16, 29, 48))

    # Animated traveler silhouette, walking across the scene.
    progress = frame_index / max(1, scene_frames - 1)
    cx = int(110 + progress * 700)
    cy = 405
    bob = int(math.sin(frame_index * 0.35) * 3)
    draw.ellipse((cx-17, cy-74+bob, cx+17, cy-40+bob), fill=(8, 12, 22))
    draw.rounded_rectangle((cx-21, cy-42+bob, cx+21, cy+20+bob), radius=12, fill=(8, 12, 22))
    stride = math.sin(frame_index * 0.45) * 18
    draw.line((cx-8, cy+15+bob, cx-16+stride, cy+65), fill=(8, 12, 22), width=13)
    draw.line((cx+8, cy+15+bob, cx+16-stride, cy+65), fill=(8, 12, 22), width=13)
    draw.line((cx-14, cy-25+bob, cx-35-stride, cy+5), fill=(8, 12, 22), width=10)
    draw.line((cx+14, cy-25+bob, cx+32+stride, cy+4), fill=(8, 12, 22), width=10)

    # Story text panel
    text = str(scene.get("text", "A new adventure begins."))
    title = str(scene.get("title", f"Scene {scene_index + 1}"))
    draw.rounded_rectangle((48, 32, 670, 190), radius=22, fill=(8, 13, 30), outline=(190, 185, 225), width=2)
    draw.text((76, 52), title[:55], font=font(25, True), fill=(255, 220, 150))
    lines = wrap_text(text, 48)[:4]
    for idx, line in enumerate(lines):
        draw.text((76, 96 + idx * 31), line, font=font(21), fill=(245, 245, 255))
    return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="output/story-video.mp4")
    args = parser.parse_args()

    scenes = read_scenes()
    if not scenes:
        raise SystemExit("No scenes found. Add story paragraphs to video/story.txt.")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg was not found on this runner.")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path("output/frames")
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True)

    frame_number = 0
    for scene_index, scene in enumerate(scenes):
        duration = max(1, float(scene.get("duration", DEFAULT_DURATION)))
        scene_frames = int(duration * FPS)
        for local_frame in range(scene_frames):
            frame = draw_scene(local_frame, scene_index, scene, scene_frames)
            frame.save(temp_dir / f"frame_{frame_number:06d}.png", optimize=True)
            frame_number += 1

    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(FPS), "-i", str(temp_dir / "frame_%06d.png"),
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ]
    subprocess.run(command, check=True)
    shutil.rmtree(temp_dir, ignore_errors=True)
    print(f"Video created: {output} ({frame_number / FPS:.1f} seconds)")


if __name__ == "__main__":
    main()
