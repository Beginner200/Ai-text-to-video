#!/usr/bin/env python3
"""Render a text-first mathematics lesson to MP4 using Pillow, espeak-ng and FFmpeg."""
import math
import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 24
OUT = Path("output/math-tricks-video.mp4")
BG = (10, 15, 30)
WHITE = (245, 248, 255)
MUTED = (166, 181, 205)
CYAN = (67, 220, 235)
YELLOW = (255, 211, 92)
GREEN = (111, 232, 164)

SCENES = [
    {
        "tag": "MENTAL MATH",
        "headline": "MULTIPLY BY 25",
        "formula": "48 × 25",
        "steps": ["Think: 25 = 100 ÷ 4", "48 × 100 = 4,800", "4,800 ÷ 4 = 1,200"],
        "answer": "1,200",
        "voice": "Here is a fast multiplication trick. To multiply any number by twenty-five, multiply it by one hundred, then divide by four. So forty-eight times twenty-five becomes forty-eight hundred divided by four. The answer is one thousand two hundred.",
        "seconds": 13,
    },
    {
        "tag": "ALGEBRA",
        "headline": "THE DIFFERENCE OF SQUARES",
        "formula": "a² − b²",
        "steps": ["Factor it into two brackets:", "(a − b)(a + b)", "Example: 13² − 7²", "(13 − 7)(13 + 7) = 6 × 20"],
        "answer": "120",
        "voice": "In algebra, remember the difference of squares. A squared minus b squared factors into a minus b, times a plus b. For thirteen squared minus seven squared, calculate six times twenty. That is one hundred twenty, without squaring both numbers first.",
        "seconds": 14,
    },
    {
        "tag": "GEOMETRY",
        "headline": "AREA OF A CIRCLE",
        "formula": "A = πr²",
        "steps": ["r means radius: center to edge", "If r = 3 cm:", "A = π × 3² = 9π", "Use π ≈ 3.14"],
        "answer": "28.26 cm²",
        "voice": "For the area of a circle, use A equals pi r squared. The radius is the distance from the center to the edge. If the radius is three centimeters, square three to get nine, then multiply by three point one four. The area is approximately twenty-eight point two six square centimeters.",
        "seconds": 14,
    },
    {
        "tag": "MENTAL MATH",
        "headline": "SQUARE A NUMBER ENDING IN 5",
        "formula": "35²",
        "steps": ["Take the first digit: 3", "Multiply it by the next number: 3 × 4 = 12", "Put 25 at the end"],
        "answer": "1,225",
        "voice": "Here is a shortcut for squaring numbers that end in five. Take the part before the five and multiply it by the next whole number. For thirty-five, that is three times four, which is twelve. Put twenty-five after it. Thirty-five squared is one thousand two hundred twenty-five.",
        "seconds": 14,
    },
    {
        "tag": "CALCULUS",
        "headline": "THE POWER RULE",
        "formula": "d/dx (xⁿ) = n xⁿ⁻¹",
        "steps": ["Bring the exponent down", "Subtract 1 from the exponent", "Example: d/dx (x⁴) = 4x³"],
        "answer": "4x³",
        "voice": "In basic calculus, the power rule helps you find derivatives. Bring the exponent down in front, then subtract one from the exponent. For x to the fourth power, the derivative is four x cubed.",
        "seconds": 13,
    },
    {
        "tag": "QUICK CHALLENGE",
        "headline": "YOUR TURN!",
        "formula": "64 × 25 = ?",
        "steps": ["Hint: multiply by 100", "Then divide by 4", "Pause and solve it!"],
        "answer": "1,600",
        "voice": "Quick challenge. What is sixty-four times twenty-five? Use the trick: multiply sixty-four by one hundred, then divide by four. The answer is one thousand six hundred. Try another one on your own.",
        "seconds": 13,
    },
    {
        "tag": "RECAP",
        "headline": "MAKE MATH SIMPLER",
        "formula": "25 × n = (100 × n) ÷ 4",
        "steps": ["Learn the pattern", "Practice with small numbers", "Understand why the shortcut works"],
        "answer": "YOU'VE GOT THIS!",
        "voice": "The secret is not memorizing random answers. It is recognizing patterns, understanding the formula, and practicing until the steps feel natural. Save this lesson and keep exploring mathematics.",
        "seconds": 12,
    },
]

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()

def centered(draw, text, y, fnt, fill):
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text(((W - (box[2] - box[0])) / 2, y), text, font=fnt, fill=fill)

def make_frame(scene, scene_index, scene_count, local_frame, total_frames):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # Restrained typography-only design: no photos, characters, or illustrations.
    d.rectangle((0, 0, W, 9), fill=CYAN)
    d.text((72, 48), "MATH / QUICK LESSONS", font=font(23, True), fill=MUTED)
    d.text((W - 250, 50), f"{scene_index + 1:02d} / {scene_count:02d}", font=font(22, True), fill=MUTED)
    d.line((72, 92, W - 72, 92), fill=(43, 58, 82), width=2)

    # Small entrance movement for text only.
    p = min(1.0, local_frame / max(1, FPS * 0.7))
    ease = 1 - (1 - p) ** 3
    tag_y = int(132 + (1 - ease) * 16)
    d.text((78, tag_y), scene["tag"], font=font(22, True), fill=CYAN)
    centered(d, scene["headline"], 188, font(36, True), WHITE)

    formula_size = 84 if len(scene["formula"]) < 18 else 64
    centered(d, scene["formula"], 270, font(formula_size, True), YELLOW)

    y = 390
    for i, line in enumerate(scene["steps"]):
        col = WHITE if i == 0 else MUTED
        d.ellipse((112, y + 10, 126, y + 24), fill=CYAN if i == 0 else (76, 99, 130))
        d.text((154, y), line, font=font(27, i == 0), fill=col)
        y += 48

    # Answer is revealed during the final third of each scene.
    if local_frame >= total_frames * 0.62:
        centered(d, scene["answer"], 590, font(42, True), GREEN)
    d.line((72, H - 54, W - 72, H - 54), fill=(43, 58, 82), width=2)
    progress = (scene_index + local_frame / max(1, total_frames)) / scene_count
    d.rectangle((72, H - 54, 72 + int((W - 144) * progress), H - 48), fill=CYAN)
    d.text((72, H - 39), "FORMULAS • SHORTCUTS • EXAMPLES", font=font(15, True), fill=MUTED)
    return im

def run(cmd):
    subprocess.run(cmd, check=True)

def probe_duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True)
    return float(result.strip())


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        video_parts, audio_parts = [], []

        # Create narration first and measure its real duration. This prevents
        # the old fixed scene limit from cutting off the final words.
        for index, scene in enumerate(SCENES):
            wav = tmp / f"voice-{index:02d}.wav"
            subprocess.run([
                "espeak-ng", "-s", "160", "-v", "en-us",
                "-w", str(wav), scene["voice"]
            ], check=True)
            speech_seconds = probe_duration(wav)
            scene["render_seconds"] = max(scene["seconds"], speech_seconds + 0.8)

        total_seconds = sum(scene["render_seconds"] for scene in SCENES)
        if not 60 <= total_seconds <= 120:
            raise RuntimeError(
                f"Rendered video would be {total_seconds:.1f} seconds; "
                "expected 60 to 120 seconds. Shorten narration or adjust scene timing."
            )

        for index, scene in enumerate(SCENES):
            frames = int(round(scene["render_seconds"] * FPS))
            video = tmp / f"scene-{index:02d}.mp4"
            proc = subprocess.Popen([
                "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
                "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                "-i", "-", "-an", "-c:v", "libx264", "-preset", "ultrafast",
                "-pix_fmt", "yuv420p", str(video)
            ], stdin=subprocess.PIPE)
            for frame_number in range(frames):
                frame = make_frame(
                    scene, index, len(SCENES), frame_number, frames
                )
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(f"FFmpeg failed rendering scene {index + 1}")
            video_parts.append(video)

            wav = tmp / f"voice-{index:02d}.wav"
            audio = tmp / f"audio-{index:02d}.m4a"
            # Keep every spoken word, then add a short natural pause.
            run([
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
                "-af", f"apad=pad_dur=0.8,atrim=duration={scene['render_seconds']}",
                "-ar", "44100", "-ac", "2", "-c:a", "aac", str(audio)
            ])
            audio_parts.append(audio)

        concat_v = tmp / "videos.txt"
        concat_a = tmp / "audios.txt"
        concat_v.write_text("".join(f"file '{p.as_posix()}'\n" for p in video_parts))
        concat_a.write_text("".join(f"file '{p.as_posix()}'\n" for p in audio_parts))
        joined_v = tmp / "joined-video.mp4"
        joined_a = tmp / "joined-audio.m4a"
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
            "-i", str(concat_v), "-c", "copy", str(joined_v)
        ])
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
            "-i", str(concat_a), "-c", "copy", str(joined_a)
        ])
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(joined_v),
            "-i", str(joined_a), "-c:v", "copy", "-c:a", "aac",
            "-shortest", "-movflags", "+faststart", str(OUT)
        ])
    print(f"Created {OUT} ({total_seconds:.1f} seconds, narration fitted to scenes)")


if __name__ == "__main__":
    main()
