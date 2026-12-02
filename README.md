# Animaker Lite — Text to Animation

A free, browser-based, code-generated 2D animation studio, with an additional GitHub Actions video generator.

## Website
Open the GitHub Pages website to create and preview storyboard animations in your browser. The site supports audio uploads and WebM export where the browser supports recording.

## Generate a video directly through GitHub
You can generate a video without opening the website:

1. Open the **Actions** tab.
2. Select **Generate Story Video**.
3. Press **Run workflow**.
4. Optionally enter a story. Separate scenes with a blank line. If you leave the field empty, the generator uses `video/story.txt`.
5. Start the workflow and wait for it to finish.
6. Open the completed run, scroll to **Artifacts**, and download **generated-story-video**. The ZIP contains `story-video.mp4`.

You can edit `video/story.txt` in the repository to save your own default story. Each paragraph becomes a scene. Advanced scenes can use `video/scenes.json` with per-scene `title`, `text`, `narration`, `duration`, `camera` (`wide`, `side`, `close`, `first-person`) and `expression` (`hopeful`, `sad`, `surprised`, `determined`).

## What it creates
The generator makes stylized 2D scenes with character faces, blinking eyes, speech-like mouth movement during narration, expressions, multiple camera views, story captions, and an optional final message. Mouth motion is a simple visual approximation, not exact phoneme lip-sync. It can generate offline text-to-speech narration with tone presets and mux the voice into the MP4. Voice is synthesized by the free open-source `espeak-ng` tool on the GitHub runner.

This is coded animation, not realistic AI-generated footage or a full character animation rig. GitHub Actions usage and artifact limits still apply.

## Run locally
Requires Python, Pillow, and FFmpeg:
```bash
python -m pip install Pillow
python video/generate_video.py
```

Output: `output/story-video.mp4`
