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

You can edit `video/story.txt` in the repository to save your own default story. Each paragraph becomes a scene. You can also adjust scene durations and titles in `video/scenes.json` (when that file is present).

## What it creates
The generator makes simple procedural 2D scenes with a twilight landscape, stars, a walking silhouette, and story text. It renders an MP4 using Python, Pillow, and FFmpeg on a GitHub Actions runner.

This is coded animation, not realistic AI-generated footage or a full character animation rig. It does not yet generate spoken narration or soundtrack automatically. GitHub Actions is the free workflow runner, subject to GitHub's usage and artifact limits.

## Run locally
Requires Python, Pillow, and FFmpeg:
```bash
python -m pip install Pillow
python video/generate_video.py
```

Output: `output/story-video.mp4`
