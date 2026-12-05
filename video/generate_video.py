#!/usr/bin/env python3
"""Create a short, procedural 2D story animation using Pillow + FFmpeg.

Input: video/story.txt (blank-line-separated scenes) or video/scenes.json.
Output: output/story-video.mp4
"""
import argparse
from array import array
import json
import math
import os
import shutil
import subprocess
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 960, 540, 24
DEFAULT_DURATION = 5
TONE_OPTIONS = {"calm":["-s","145","-p","42"],"excited":["-s","190","-p","68"],"sad":["-s","125","-p","32"],"dramatic":["-s","155","-p","25"],"neutral":["-s","165","-p","50"]}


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


def draw_character(draw, cx, cy, scale=1.0, expression="hopeful", side=False, frame=0, speaking=False, gesture="walk", look_direction="forward"):
    s=scale; ink=(25,24,43); robe=(38,56,102); skin=(238,190,148); hair=(30,25,43)
    # Grounding shadow keeps the character visually connected to the scene.
    shadow_width = int(48 * s)
    draw.ellipse((cx-shadow_width, cy+98*s, cx+shadow_width, cy+113*s), fill=(24,31,49))
    draw.polygon([(cx-34*s,cy-12*s),(cx+34*s,cy-12*s),(cx+52*s,cy+92*s),(cx-52*s,cy+92*s)],fill=robe)
    draw.rectangle((cx-10*s,cy-30*s,cx+10*s,cy-8*s),fill=skin)
    draw.ellipse((cx-32*s,cy-92*s,cx+32*s,cy-28*s),fill=skin,outline=ink,width=max(1,int(2*s)))
    draw.pieslice((cx-35*s,cy-100*s,cx+35*s,cy-32*s),180,360,fill=hair)
    draw.polygon([(cx-30*s,cy-66*s),(cx-8*s,cy-82*s),(cx+2*s,cy-62*s),(cx+22*s,cy-78*s),(cx+30*s,cy-56*s)],fill=hair)
    ey=cy-60*s
    blink = (frame % 83) in range(0, 4)
    gaze_shift = -3*s if look_direction == "left" else (3*s if look_direction == "right" else 0)
    if blink:
        if side: draw.line((cx+7*s,ey+1*s,cx+15*s,ey+1*s),fill=ink,width=max(1,int(2*s)))
        else:
            for ex in (-13,13): draw.line((cx+(ex-4)*s,ey+1*s,cx+(ex+4)*s,ey+1*s),fill=ink,width=max(1,int(2*s)))
    elif side: draw.ellipse((cx+8*s+gaze_shift,ey-3*s,cx+14*s+gaze_shift,ey+4*s),fill=ink)
    else:
        for ex in (-13,13): draw.ellipse((cx+(ex-3)*s+gaze_shift,ey-3*s,cx+(ex+3)*s+gaze_shift,ey+4*s),fill=ink)
    # Brows and cheek color make emotional states legible even at medium shots.
    brow_y=ey-12*s
    if expression=="sad":
        draw.line((cx-20*s,brow_y+3*s,cx-7*s,brow_y-2*s),fill=ink,width=max(1,int(3*s)))
        draw.line((cx+7*s,brow_y-2*s,cx+20*s,brow_y+3*s),fill=ink,width=max(1,int(3*s)))
        draw.ellipse((cx-25*s,cy-48*s,cx-17*s,cy-40*s),fill=(220,135,145))
    elif expression=="surprised":
        draw.arc((cx-23*s,brow_y-8*s,cx-5*s,brow_y+5*s),185,350,fill=ink,width=max(1,int(3*s)))
        draw.arc((cx+5*s,brow_y-8*s,cx+23*s,brow_y+5*s),190,355,fill=ink,width=max(1,int(3*s)))
    elif expression=="determined":
        draw.line((cx-21*s,brow_y,cx-6*s,brow_y+4*s),fill=ink,width=max(1,int(3*s)))
        draw.line((cx+6*s,brow_y+4*s,cx+21*s,brow_y),fill=ink,width=max(1,int(3*s)))
    else:
        draw.arc((cx-22*s,brow_y-7*s,cx-5*s,brow_y+5*s),190,345,fill=ink,width=max(1,int(2*s)))
        draw.arc((cx+5*s,brow_y-7*s,cx+22*s,brow_y+5*s),195,350,fill=ink,width=max(1,int(2*s)))
    my=cy-43*s
    mouth_open = speaking and (frame % 8 in (2, 3, 4))
    if mouth_open:
        draw.ellipse((cx-5*s,my-3*s,cx+5*s,my+9*s),fill=ink)
        draw.ellipse((cx-2*s,my+4*s,cx+2*s,my+7*s),fill=(205,105,110))
    elif expression=="sad": draw.arc((cx-9*s,my-2*s,cx+9*s,my+10*s),190,350,fill=ink,width=max(1,int(2*s)))
    elif expression=="surprised": draw.ellipse((cx-5*s,my-2*s,cx+5*s,my+8*s),outline=ink,width=max(1,int(2*s)))
    elif expression=="determined": draw.line((cx-8*s,my+3*s,cx+8*s,my+1*s),fill=ink,width=max(1,int(2*s)))
    else: draw.arc((cx-10*s,my-6*s,cx+10*s,my+7*s),10,170,fill=ink,width=max(1,int(2*s)))
    draw.rectangle((cx-39*s,cy+17*s,cx+39*s,cy+25*s),fill=(231,185,99))
    # Expressive acting poses override the normal walking arm swing.
    swing=math.sin(frame*.22)*13*s
    if gesture=="reach":
        draw.line((cx-25*s,cy+4*s,cx-54*s,cy+40*s+swing),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+62*s,cy-58*s),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx-61*s,cy+34*s+swing,cx-47*s,cy+48*s+swing),fill=skin)
        draw.ellipse((cx+55*s,cy-66*s,cx+69*s,cy-52*s),fill=skin)
    elif gesture=="celebrate":
        lift=math.sin(frame*.24)*4*s
        draw.line((cx-25*s,cy+4*s,cx-58*s,cy-47*s-lift),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+58*s,cy-47*s-lift),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx-65*s,cy-55*s-lift,cx-51*s,cy-41*s-lift),fill=skin)
        draw.ellipse((cx+51*s,cy-55*s-lift,cx+65*s,cy-41*s-lift),fill=skin)
    elif gesture=="comfort":
        draw.line((cx-25*s,cy+4*s,cx-55*s,cy+35*s+swing),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+62*s,cy-5*s),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx+55*s,cy-12*s,cx+69*s,cy+2*s),fill=skin)
        draw.ellipse((cx-62*s,cy+29*s+swing,cx-48*s,cy+43*s+swing),fill=skin)
    elif gesture=="point":
        point_bob=math.sin(frame*.18)*3*s
        draw.line((cx-25*s,cy+4*s,cx-54*s,cy+40*s+swing),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+69*s,cy-42*s+point_bob),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx+63*s,cy-49*s+point_bob,cx+77*s,cy-35*s+point_bob),fill=skin)
        draw.ellipse((cx-61*s,cy+34*s+swing,cx-47*s,cy+48*s+swing),fill=skin)
    elif gesture=="flinch":
        draw.line((cx-25*s,cy+4*s,cx-39*s,cy-36*s),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+39*s,cy-36*s),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx-46*s,cy-44*s,cx-32*s,cy-30*s),fill=skin)
        draw.ellipse((cx+32*s,cy-44*s,cx+46*s,cy-30*s),fill=skin)
    elif gesture=="wave":
        wave=math.sin(frame*.32)*8*s
        draw.line((cx-25*s,cy+4*s,cx-54*s,cy+40*s+swing),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+58*s,cy-45*s+wave),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx+51*s,cy-56*s+wave,cx+65*s,cy-42*s+wave),fill=skin)
        draw.ellipse((cx-61*s,cy+34*s+swing,cx-47*s,cy+48*s+swing),fill=skin)
    else:
        draw.line((cx-25*s,cy+4*s,cx-54*s,cy+40*s+swing),fill=robe,width=max(4,int(15*s)))
        draw.line((cx+25*s,cy+4*s,cx+54*s,cy+28*s-swing),fill=robe,width=max(4,int(15*s)))
        draw.ellipse((cx-61*s,cy+34*s+swing,cx-47*s,cy+48*s+swing),fill=skin)
        draw.ellipse((cx+47*s,cy+22*s-swing,cx+61*s,cy+36*s-swing),fill=skin)
    step=math.sin(frame*.22)*9*s
    if gesture=="kneel":
        # Folded legs and a lowered posture create a clear kneeling silhouette.
        draw.line((cx-17*s,cy+82*s,cx-42*s,cy+103*s,cx-60*s,cy+103*s),fill=(38,38,55),width=max(4,int(9*s)),joint="curve")
        draw.line((cx+17*s,cy+82*s,cx+42*s,cy+103*s,cx+60*s,cy+103*s),fill=(38,38,55),width=max(4,int(9*s)),joint="curve")
        draw.ellipse((cx-67*s,cy+98*s,cx-48*s,cy+108*s),fill=(30,27,39))
        draw.ellipse((cx+48*s,cy+98*s,cx+67*s,cy+108*s),fill=(30,27,39))
    else:
        draw.line((cx-17*s,cy+84*s,cx-20*s+step,cy+104*s),fill=(38,38,55),width=max(3,int(7*s)))
        draw.line((cx+17*s,cy+84*s,cx+20*s-step,cy+104*s),fill=(38,38,55),width=max(3,int(7*s)))
        draw.ellipse((cx-29*s+step,cy+99*s,cx-12*s+step,cy+107*s),fill=(30,27,39))
        draw.ellipse((cx+11*s-step,cy+99*s,cx+29*s-step,cy+107*s),fill=(30,27,39))

    # Finished-cartoon character pass: costume seams, highlights, facial accents,
    # articulated cuffs and boots give the simple shapes a designed animation look.
    line_w=max(1,int(2.2*s))
    draw.arc((cx-29*s,cy-88*s,cx+29*s,cy-31*s),205,330,fill=(255,222,190),width=max(1,int(2*s)))
    draw.ellipse((cx-24*s,cy-49*s,cx-18*s,cy-43*s),fill=(247,160,151))
    draw.ellipse((cx+18*s,cy-49*s,cx+24*s,cy-43*s),fill=(247,160,151))
    draw.ellipse((cx-3*s,cy-48*s,cx+1*s,cy-44*s),fill=(190,119,91))
    # A layered fringe and small hair glint make the head silhouette more intentional.
    draw.arc((cx-31*s,cy-99*s,cx+31*s,cy-52*s),190,330,fill=(92,78,105),width=max(1,int(3*s)))
    draw.line((cx-17*s,cy-89*s,cx-8*s,cy-94*s),fill=(118,103,130),width=max(1,int(2*s)))
    # Tailored tunic details and a warm collar.
    draw.line((cx-23*s,cy-7*s,cx,cy+9*s,cx+23*s,cy-7*s),fill=(113,147,191),width=max(1,int(3*s)),joint="curve")
    draw.line((cx,cy+11*s,cx,cy+82*s),fill=(76,101,145),width=max(1,int(2*s)))
    draw.line((cx-38*s,cy+31*s,cx-31*s,cy+79*s),fill=(91,119,160),width=max(1,int(2*s)))
    draw.line((cx+38*s,cy+31*s,cx+31*s,cy+79*s),fill=(91,119,160),width=max(1,int(2*s)))
    draw.rounded_rectangle((cx-7*s,cy+17*s,cx+7*s,cy+25*s),radius=max(1,int(2*s)),fill=(255,220,139),outline=(108,75,48),width=1)
    # Small articulated knees, boot cuffs and toe highlights.
    for leg_x in (cx-19*s,cx+19*s):
        draw.ellipse((leg_x-4*s,cy+91*s,leg_x+4*s,cy+99*s),fill=(70,74,102))
    for shoe_x in (cx-21*s+step,cx+21*s-step):
        draw.arc((shoe_x-13*s,cy+99*s,shoe_x+13*s,cy+111*s),185,350,fill=(111,105,139),width=max(1,int(2*s)))
    # Gentle breathing and anticipation are visible even in a held pose.
    if gesture not in ("kneel","flinch"):
        breath=int(math.sin(frame*.12)*1.5*s)
        draw.line((cx-12*s,cy+42*s+breath,cx+12*s,cy+42*s+breath),fill=(126,151,184),width=1)


_BACKGROUND_CACHE = {}

def scene_theme(scene):
    text=(str(scene.get("title",""))+" "+str(scene.get("text",""))).lower()
    if any(word in text for word in ("doorway","door","portal","ancient")): return "portal"
    if any(word in text for word in ("forest","woods","tree","light flickered")): return "forest"
    if any(word in text for word in ("beyond","world","new beginning","magic")): return "wonder"
    if any(word in text for word in ("sunrise","morning","brave choice","summit")): return "dawn"
    return "mountain"


def background_for_scene(scene_index, scene):
    theme=scene_theme(scene)
    key=(scene_index,theme)
    if key in _BACKGROUND_CACHE: return _BACKGROUND_CACHE[key]
    image=Image.new("RGB",(WIDTH,HEIGHT)); draw=ImageDraw.Draw(image)
    palettes={
        "mountain":((12,22,58),(92,56,112)),
        "forest":((5,32,48),(23,76,67)),
        "portal":((20,17,58),(78,37,112)),
        "wonder":((27,61,112),(210,117,105)),
        "dawn":((68,89,147),(244,165,111)),
    }
    top,bottom=palettes[theme]
    for y in range(HEIGHT):
        t=y/HEIGHT
        color=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        draw.line((0,y,WIDTH,y),fill=color)
    # Night sky and distant landscape are drawn once per scene and cached.
    if theme in ("mountain","forest","portal"):
        for i in range(75):
            x=(i*137+scene_index*83)%WIDTH; y=(i*71+scene_index*31)%280; r=1+(i%3==0)
            draw.ellipse((x-r,y-r,x+r,y+r),fill=(225,231,255))
        draw.ellipse((760,58,840,138),fill=(245,231,190))
        draw.ellipse((778,45,858,125),fill=(25,35,78))
    if theme=="forest":
        draw.polygon([(0,330),(130,190),(260,360),(420,170),(590,360),(760,190),(960,350),(960,540),(0,540)],fill=(12,48,55))
        for x in range(-20,WIDTH,115):
            draw.rectangle((x+38,290,x+58,490),fill=(20,37,43))
            draw.polygon([(x,330),(x+48,205),(x+96,330)],fill=(13,64,60))
            draw.polygon([(x+7,280),(x+48,160),(x+89,280)],fill=(17,79,68))
        draw.rectangle((0,440,WIDTH,HEIGHT),fill=(12,32,37))
    elif theme=="portal":
        draw.polygon([(0,350),(170,230),(330,370),(500,210),(700,365),(860,240),(960,330),(960,540),(0,540)],fill=(39,42,93))
        draw.polygon([(0,410),(210,315),(390,420),(620,300),(800,420),(960,320),(960,540),(0,540)],fill=(23,33,70))
        draw.ellipse((370,165,590,405),outline=(98,218,255),width=16)
        draw.ellipse((390,185,570,385),outline=(210,155,255),width=7)
        draw.rectangle((0,440,WIDTH,HEIGHT),fill=(15,24,49))
    elif theme=="wonder":
        draw.ellipse((690,85,830,225),fill=(255,216,148))
        draw.polygon([(0,360),(140,250),(310,370),(500,240),(700,370),(860,250),(960,340),(960,540),(0,540)],fill=(63,82,125))
        draw.polygon([(0,425),(180,320),(370,430),(610,305),(800,430),(960,335),(960,540),(0,540)],fill=(44,64,100))
        draw.rectangle((0,440,WIDTH,HEIGHT),fill=(37,50,78))
    elif theme=="dawn":
        draw.ellipse((700,210,850,360),fill=(255,218,155))
        draw.polygon([(0,365),(160,250),(320,370),(520,230),(720,370),(860,270),(960,350),(960,540),(0,540)],fill=(100,91,130))
        draw.polygon([(0,430),(200,320),(390,430),(610,310),(820,430),(960,340),(960,540),(0,540)],fill=(65,76,112))
        draw.rectangle((0,440,WIDTH,HEIGHT),fill=(46,55,84))
    else:
        draw.polygon([(0,330),(150,210),(300,350),(470,230),(680,365),(830,245),(960,340),(960,540),(0,540)],fill=(43,57,105))
        draw.polygon([(0,405),(190,310),(370,420),(600,300),(790,420),(960,320),(960,540),(0,540)],fill=(24,40,73))
        draw.rectangle((0,440,WIDTH,HEIGHT),fill=(16,29,48))
    _BACKGROUND_CACHE[key]=image
    return image


def draw_dragon(draw, x, y, frame=0, scale=1.0, carrying_star=False, expression="happy", speaking=False, look_direction="forward", flying=False):
    """A friendly dragon with expressive eyes, blinking, and emotion-matched mouth shapes."""
    s = scale
    # Flight uses a wider wing stroke and buoyant vertical movement; grounded scenes keep a softer hover.
    flap = math.sin(frame * (0.34 if flying else 0.22)) * (23 if flying else 12)
    hover = math.sin(frame * (0.13 if flying else 0.075)) * (8 if flying else 2.5)
    y += int(hover)
    tail_sway = math.sin(frame * 0.16) * (13 if flying else 5)
    body = (78, 190, 166); belly = (167, 235, 196); ink = (24, 48, 66)
    # Tail follows the dragon's momentum with a soft delayed sway.
    draw.line((x-28*s,y+12*s,x-55*s,y+28*s+tail_sway*s,x-72*s,y+18*s+tail_sway*s), fill=body, width=max(3,int(9*s)), joint="curve")
    draw.ellipse((x-38*s,y-8*s,x+34*s,y+38*s), fill=body, outline=ink, width=max(1,int(2*s)))
    draw.ellipse((x-12*s,y+5*s,x+24*s,y+33*s), fill=belly)
    # Rounded belly plates and tiny scale freckles add a hand-inked cartoon finish.
    for plate in range(3):
        py=y+11*s+plate*7*s
        draw.arc((x-8*s,py-5*s,x+22*s,py+7*s),5,175,fill=(105,190,160),width=max(1,int(1.5*s)))
    for dot_x,dot_y in ((-25,-1),(-18,8),(-30,15),(4,-3)):
        draw.ellipse((x+dot_x*s,y+dot_y*s,x+(dot_x+3)*s,y+(dot_y+3)*s),fill=(126,218,184))
    # Broad, animated wings: flight strokes open farther and fold closer on recovery.
    wing_reach = 48 if flying else 43
    wing_tip_y = -42 if flying else -35
    draw.polygon([(x-12*s,y),(x-(wing_reach+8)*s,y+wing_tip_y*s-flap*s),(x-30*s,y+8*s),(x-19*s,y-8*s)], fill=(93,165,220), outline=ink)
    draw.polygon([(x+8*s,y),(x+(wing_reach+8)*s,y+(wing_tip_y-2)*s+flap*s),(x+25*s,y+10*s),(x+17*s,y-8*s)], fill=(93,165,220), outline=ink)
    # Wing membrane ribs stay attached to the moving wings, like traditional cel animation.
    draw.line((x-13*s,y-1*s,x-(wing_reach+5)*s,y+wing_tip_y*s-flap*s),fill=(50,116,166),width=max(1,int(2*s)))
    draw.line((x+10*s,y-1*s,x+(wing_reach+5)*s,y+(wing_tip_y-2)*s+flap*s),fill=(50,116,166),width=max(1,int(2*s)))
    # The head subtly turns toward story action; eyes glance toward Mira or the star.
    turn = math.sin(frame * 0.045) * 4 + ({"left": -5, "right": 5}.get(look_direction, 0))
    hx = x + turn * s
    draw.ellipse((hx+18*s,y-35*s,hx+66*s,y+10*s), fill=body, outline=ink, width=max(1,int(2*s)))
    draw.ellipse((hx+53*s,y-18*s,hx+73*s,y-3*s), fill=body, outline=ink, width=max(1,int(2*s)))
    # Muzzle highlight, nostrils and cheek blush make the dragon read as a mascot.
    draw.ellipse((hx+57*s,y-14*s,hx+68*s,y-5*s),fill=(124,218,190))
    draw.ellipse((hx+65*s,y-13*s,hx+68*s,y-10*s),fill=ink)
    draw.ellipse((hx+58*s,y-14*s,hx+61*s,y-11*s),fill=ink)
    draw.ellipse((hx+35*s,y-7*s,hx+45*s,y+1*s),fill=(117,205,177))
    draw.polygon([(hx+28*s,y-31*s),(hx+24*s,y-47*s),(hx+41*s,y-33*s)], fill=(245,205,116), outline=ink)
    draw.polygon([(hx+49*s,y-30*s),(hx+57*s,y-45*s),(hx+61*s,y-25*s)], fill=(245,205,116), outline=ink)
    blink = (frame % 91) in range(0, 4)
    eye_glance = {"left": -2*s, "right": 2*s}.get(look_direction, 0)
    if blink:
        draw.line((hx+47*s,y-20*s,hx+56*s,y-20*s),fill=ink,width=max(1,int(2*s)))
    else:
        draw.ellipse((hx+48*s+eye_glance,y-25*s,hx+56*s+eye_glance,y-16*s), fill=ink)
        draw.ellipse((hx+50*s+eye_glance,y-24*s,hx+53*s+eye_glance,y-21*s), fill=(255,250,230))
    # Brows and mouth make the dragon react to the current story beat.
    if expression == "surprised":
        draw.arc((hx+45*s,y-36*s,hx+59*s,y-25*s),190,350,fill=ink,width=max(1,int(2*s)))
    elif expression == "sad":
        draw.line((hx+46*s,y-31*s,hx+55*s,y-34*s),fill=ink,width=max(1,int(2*s)))
    else:
        draw.arc((hx+45*s,y-34*s,hx+59*s,y-25*s),190,345,fill=ink,width=max(1,int(2*s)))
    if speaking and frame % 9 in (2,3,4):
        draw.ellipse((hx+54*s,y-8*s,hx+65*s,y+1*s),fill=(37,42,56))
    elif expression == "sad":
        draw.arc((hx+54*s,y-8*s,hx+66*s,y+2*s),190,350,fill=ink,width=max(1,int(2*s)))
    elif expression == "surprised":
        draw.ellipse((hx+56*s,y-9*s,hx+64*s,y-1*s),outline=ink,width=max(1,int(2*s)))
    else:
        draw.arc((hx+53*s,y-12*s,hx+68*s,y-1*s),10,165,fill=ink,width=max(1,int(2*s)))
    # Feet tuck slightly during flight and relax while hovering near the ground.
    foot_drop = 22 if flying else 29
    for fx in (x-20*s,x+18*s):
        tuck = math.sin(frame*.22)*2*s if flying else 0
        draw.ellipse((fx-7*s,y+foot_drop*s+tuck,fx+8*s,y+(foot_drop+10)*s+tuck), fill=(245,205,116), outline=ink)
    if carrying_star:
        points=[]
        for i in range(10):
            a=-math.pi/2+i*math.pi/5
            r=(17 if i%2==0 else 8)*s
            points.append((x+83*s+math.cos(a)*r,y-18*s+math.sin(a)*r))
        draw.polygon(points, fill=(255,224,116), outline=(255,250,210))
        draw.ellipse((x+67*s,y-35*s,x+99*s,y-3*s), outline=(255,224,116), width=max(1,int(2*s)))


def draw_bell(draw, x, y, frame=0, scale=1.0):
    """A tiny floating bell with a gentle swing and visible sound ripples."""
    s=scale
    swing=math.sin(frame*.19)*7*s
    bx=x+swing
    pulse=0.5+0.5*math.sin(frame*.24)
    glow=int(5+7*pulse)
    draw.ellipse((bx-22*s-glow,y-22*s-glow,bx+22*s+glow,y+22*s+glow),
                 outline=(255,219,135),width=max(1,int(2*s)))
    draw.arc((bx-13*s,y-15*s,bx+13*s,y+14*s),180,360,
             fill=(255,239,181),width=max(2,int(3*s)))
    draw.polygon([(bx-13*s,y-5*s),(bx+13*s,y-5*s),
                  (bx+17*s,y+12*s),(bx-17*s,y+12*s)],
                 fill=(246,190,91),outline=(116,78,44))
    draw.ellipse((bx-5*s,y+10*s,bx+5*s,y+19*s),fill=(255,221,139))
    # Sound waves expand and fade in alternating beats.
    for wave_index in range(2):
        phase=(frame+wave_index*9)%34
        radius=(13+phase*.65)*s
        if phase<25:
            draw.arc((bx-26*s-radius,y-17*s-radius,
                      bx-26*s+radius,y-17*s+radius),285,75,
                     fill=(255,224,150),width=max(1,int(2*s)))
            draw.arc((bx+26*s-radius,y-17*s-radius,
                      bx+26*s+radius,y-17*s+radius),105,255,
                     fill=(255,224,150),width=max(1,int(2*s)))


def draw_lantern(draw, x, y, frame=0, scale=1.0):
    s=scale
    # Layered warm halos pulse gently around the lantern.
    pulse=0.5+0.5*math.sin(frame*.18)
    glow=4+int(pulse*5)
    draw.ellipse((x-25*s-glow,y-29*s-glow,x+25*s+glow,y+29*s+glow), fill=(255,211,112))
    draw.ellipse((x-18*s,y-24*s,x+18*s,y+24*s), fill=(255,225,145))
    draw.rounded_rectangle((x-13*s,y-19*s,x+13*s,y+19*s), radius=max(2,int(4*s)), fill=(255,235,166), outline=(116,78,44), width=max(1,int(2*s)))
    # A dancing flame changes height and leans slightly as it flickers.
    flame_height=(10+3*math.sin(frame*.31))*s
    lean=2*math.sin(frame*.23)*s
    flame=[(x,y+10*s),(x-5*s+lean,y+3*s),(x-3*s+lean,y-flame_height*.45),(x+lean,y-flame_height),(x+5*s+lean,y-flame_height*.35),(x+4*s,y+3*s)]
    draw.polygon(flame,fill=(255,174,65))
    draw.ellipse((x-2*s+lean,y-5*s,x+3*s+lean,y+5*s),fill=(255,250,205))
    draw.arc((x-10*s,y-31*s,x+10*s,y-9*s),180,360,fill=(245,205,116),width=max(2,int(3*s)))
    draw.line((x-8*s,y+23*s,x+8*s,y+23*s),fill=(116,78,44),width=max(1,int(2*s)))

def add_soft_glow(image, cx, cy, radius, color, frame=0):
    """Composite a lightweight, pulsing radial light spill behind a practical light source."""
    pulse = 0.94 + 0.06 * math.sin(frame * 0.16)
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(layer)
    # Broad, faint outer rings keep the effect atmospheric rather than a hard disc.
    for ring in range(7, 0, -1):
        r = int(radius * ring / 7 * pulse)
        alpha = int((8 + (7-ring)*2) * (1.0 - ring/10))
        glow_draw.ellipse((cx-r, cy-r, cx+r, cy+r),
                          fill=(*color, max(2, alpha)))
    return Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")


def draw_scene(frame_index, scene_index, scene, scene_frames, message_mode=False):
    image=background_for_scene(scene_index, scene).copy()
    draw=ImageDraw.Draw(image)
    progress=frame_index/max(1,scene_frames-1)
    # Ease character travel so arrivals and departures feel less mechanical.
    motion_progress=progress*progress*(3-2*progress)
    # More readable squash-and-stretch rhythm: a soft settle, then a buoyant rise.
    bob=int(math.sin(frame_index*.31)*5)
    acting_breath=1.0+0.018*math.sin(frame_index*.16)
    camera=scene_camera(scene, scene_index)
    expression=str(scene.get("expression",["hopeful","determined","surprised","hopeful"][scene_index%4])).lower()
    scene_words=(str(scene.get("title",""))+" "+str(scene.get("text",""))).lower()
    # Let the emotional language of each scene drive the character's face.
    if any(w in scene_words for w in ("shivering","afraid","worried","lost","dark forest","storm")):
        expression = "sad"
    if any(w in scene_words for w in ("startled","thunder","tumbled","suddenly")):
        expression = "surprised"
    if any(w in scene_words for w in ("bravery","took a breath","stepped forward","faced her fear","touched")):
        expression = "determined"
    if any(w in scene_words for w in ("laughed","warm light","guiding","home","never went out")):
        expression = "hopeful"
    speech_active = frame_index / FPS < float(scene.get("speech_duration", 0.0))
    dragon_speaking = speech_active and any(w in scene_words for w in ("said","whispered","laughed","called"))
    character_speaking = speech_active and not dragon_speaking
    reunion=any(w in scene_words for w in ("curled","shivering","laughed","placed the star"))
    # Choose readable full-body acting from the story beat, not just a walking loop.
    if reunion:
        gesture="kneel"
    elif any(w in scene_words for w in ("celebrated","cheered","victory","finally safe","rejoiced")):
        gesture="celebrate"
    elif any(w in scene_words for w in ("comforted","reassured","held","gentle","don't be afraid")):
        gesture="comfort"
    elif any(w in scene_words for w in ("pointed","look over there","follow me","showed the way")):
        gesture="point"
    elif any(w in scene_words for w in ("startled","shocked","thunder","suddenly appeared","jumped back")):
        gesture="flinch"
    elif any(w in scene_words for w in ("touched","touch the","stepped forward","placed the star")):
        gesture="reach"
    elif any(w in scene_words for w in ("laughed","guiding","home","waved")):
        gesture="wave"
    else:
        gesture="walk"

    # Stage each scene as a performance: react, act, then let the emotion settle.
    if gesture == "flinch" and progress > 0.52:
        gesture = "comfort" if any(w in scene_words for w in ("afraid", "worried", "shivering")) else "determined"
    elif gesture == "reach":
        if progress < 0.24:
            gesture = "walk"
        elif progress > 0.86:
            gesture = "comfort" if reunion else "wave"
    elif gesture == "celebrate" and progress < 0.34:
        gesture = "comfort"
    elif gesture == "wave" and progress < 0.22:
        gesture = "walk"

    if any(w in scene_words for w in ("startled", "suddenly", "thunder", "appeared")):
        if progress > 0.28 and expression == "surprised":
            expression = "determined" if any(w in scene_words for w in ("bravery", "stepped forward", "faced")) else "hopeful"
    if reunion and progress > 0.68:
        expression = "hopeful"

    # Choreograph encounters across the frame: both characters approach one another.
    encounter = any(w in scene_words for w in ("dragon","found","shivering","placed the star","lost star"))
    if reunion:
        character_x = int(690 - 55 * motion_progress)
        dragon_x = int(405 + 65 * motion_progress)
        draw_character(draw,character_x,365+bob,0.92*acting_breath,"hopeful",side=True,frame=frame_index,speaking=character_speaking,gesture="kneel",look_direction="left")
    elif camera=="first-person":
        character_x = 480
        draw.polygon([(0,540),(110,430),(245,455),(320,540)],fill=(38,56,102))
        draw.polygon([(960,540),(850,430),(715,455),(640,540)],fill=(38,56,102))
        draw.ellipse((430,300,530,400),outline=(245,205,125),width=5); draw.line((480,315,480,385),fill=(255,240,190),width=4)
        draw.text((480,235),"YOUR VIEW",font=font(18,True),fill=(255,220,150),anchor="mm")
    elif camera=="close":
        character_x = 480
        draw_character(draw,character_x,365+bob,1.65*acting_breath,expression,frame=frame_index,speaking=character_speaking,gesture=gesture,look_direction="left" if "lantern" in scene_words else "right")
    elif encounter:
        character_x = int(250 + 175 * motion_progress)
        draw_character(draw,character_x,375+bob,1.15*acting_breath,expression,True,frame_index,speaking=character_speaking,gesture=gesture,look_direction="right")
    elif camera=="side":
        character_x = int(210+motion_progress*540)
        draw_character(draw,character_x,375+bob,1.15*acting_breath,expression,True,frame_index,speaking=character_speaking,gesture=gesture,look_direction="right")
    else:
        character_x = int(180+motion_progress*600)
        draw_character(draw,character_x,380+bob,1.0*acting_breath,expression,frame=frame_index,speaking=character_speaking,gesture=gesture,look_direction="left" if "lantern" in scene_words else "forward")
    if "dragon" in scene_words or reunion:
        flight_beat = any(w in scene_words for w in ("spread through the clouds", "guiding every lost traveler", "soared into the sky"))
        if not reunion:
            dragon_x = int(735 - 125 * motion_progress) if encounter else 640
            if flight_beat:
                # After the star is restored, the dragon makes a gentle rising glide.
                dragon_x += int(105 * motion_progress)
        dragon_y=390+bob+int(math.sin(frame_index*.28)*5) if reunion else 365+bob+int(math.sin(frame_index*.28)*5)
        if flight_beat:
            dragon_y -= int(92 * progress)
        transfer_scene = "star" in scene_words and any(w in scene_words for w in ("placed","carrying","put"))
        handoff_progress = max(0.0, min(1.0, (progress - 0.22) / 0.62)) if transfer_scene else 0.0
        dragon_expression = "surprised" if any(w in scene_words for w in ("found","suddenly","appeared","glowed")) else ("sad" if any(w in scene_words for w in ("shivering","lost","afraid","worried")) else ("happy" if any(w in scene_words for w in ("laughed","happily","home","reunion","warm light")) else expression))
        dragon_frame = frame_index
        dragon_gaze = "left" if reunion else ("right" if "lantern" in scene_words else "forward")
        # The dragon notices the action, then turns toward Mira.
        if encounter and not reunion and progress > 0.58:
            dragon_gaze = "left"
        if reunion and progress < 0.22:
            dragon_expression = "sad" if any(w in scene_words for w in ("shivering", "lost", "afraid")) else dragon_expression
        elif reunion and progress > 0.68:
            dragon_expression = "happy"
        dragon_carries_star = "star" in scene_words
        if transfer_scene:
            # The dragon follows the moving star, then turns to Mira and celebrates.
            if handoff_progress < 0.92:
                dragon_gaze = "left"
                dragon_expression = "surprised" if handoff_progress > 0.08 else "sad"
            else:
                dragon_gaze = "left"
                dragon_expression = "happy"
                dragon_frame += int(8 * math.sin(frame_index * 0.55))
                dragon_y -= int(4 * abs(math.sin(frame_index * 0.42)))
            dragon_carries_star = handoff_progress < 0.92
        draw_dragon(draw, dragon_x, dragon_y, dragon_frame, 1.05 if reunion else 1.25, carrying_star=dragon_carries_star, expression=dragon_expression, speaking=dragon_speaking, look_direction=dragon_gaze, flying=flight_beat or any(w in scene_words for w in ("flew","flying","soared","hovered","take flight")))
    if "bell" in scene_words or "calling for help" in scene_words:
        # The bell becomes a visible clue, matching the sound that draws Mira onward.
        bell_y = 278 + int(math.sin(frame_index*.12)*7)
        draw_bell(draw, 790, bell_y, frame_index, 1.0)
    if "lantern" in scene_words and camera != "first-person":
        lantern_x = max(115, min(650, character_x - 145))
        draw_lantern(draw, lantern_x, 365+bob, frame_index, 1.0)
        image = add_soft_glow(image, lantern_x, 365+bob, 112, (255, 174, 72), frame_index)
        draw = ImageDraw.Draw(image)
    # A brief lightning flash gives storm scenes a visible dramatic beat.
    if any(word in scene_words for word in ("storm","thunder","lightning")):
        flash_phase = frame_index % 192
        if flash_phase < 5:
            flash = Image.new("RGBA", (WIDTH, HEIGHT), (220, 235, 255, 34 if flash_phase > 2 else 68))
            image = Image.alpha_composite(image.convert("RGBA"), flash).convert("RGB")
            draw = ImageDraw.Draw(image)
            bolt = [(760, 0), (720, 88), (748, 88), (690, 190), (730, 178), (675, 275)]
            draw.line(bolt, fill=(210, 225, 255), width=8, joint="curve")
            draw.line(bolt, fill=(255, 255, 238), width=3, joint="curve")
    # Story-specific visual actions: weather, a rune door opening, and the star's return.
    if any(word in scene_words for word in ("storm","rain","swallowed")):
        # Layered rain at different speeds creates depth instead of a flat pattern.
        for drop in range(125):
            speed = 8 + (drop % 4) * 4
            rx=(drop*97+frame_index*speed)%WIDTH
            ry=(drop*53+frame_index*(speed+5))%HEIGHT
            length = 10 + (drop % 3) * 5
            rain_color = (115,155,198) if drop % 3 else (175,205,230)
            draw.line((rx,ry,rx-5,ry+length),fill=rain_color,width=1 if drop % 3 else 2)
        # Small ground splashes add a sense of wet weather near the bottom edge.
        for splash in range(18):
            sx=(splash*59+frame_index*7)%WIDTH
            sy=HEIGHT-18-(splash%4)*7
            if (frame_index+splash*3)%17 < 5:
                draw.arc((sx-5,sy-3,sx+5,sy+3),180,350,fill=(145,185,218),width=1)
    if any(word in scene_words for word in ("doorway","ancient symbol","door would")):
        # A stone frame with two panels that part as the scene progresses.
        open_amount=int((0.15+0.75*progress)*92) if any(word in scene_words for word in ("touch","stepped","open")) else 12
        draw.rounded_rectangle((365,145,595,445),radius=24,outline=(177,153,226),width=13)
        draw.rectangle((380,160,480-open_amount,440),fill=(67,61,111),outline=(220,196,255),width=4)
        draw.rectangle((480+open_amount,160,580,440),fill=(67,61,111),outline=(220,196,255),width=4)
        for yy in (205,285,365):
            draw.ellipse((466,yy-5,474,yy+5),fill=(255,220,135))
        if open_amount>45:
            ray_pulse = 0.72 + 0.28 * math.sin(frame_index * 0.19)
            for ray in range(11):
                xx=480+(ray-5)*25
                ray_width = 2 if ray % 2 else 3
                ray_color = (255, int(210 + 35 * ray_pulse), int(145 + 70 * ray_pulse))
                draw.line((480,300,xx,145),fill=ray_color,width=ray_width)
            halo = int(8 + 5 * math.sin(frame_index * 0.22))
            draw.ellipse((450-halo,270-halo,510+halo,330+halo),outline=(255,238,180),width=3)
    if "star" in scene_words and any(word in scene_words for word in ("lantern","placed","warm light")):
        # Time the handoff: the star leaves the dragon, arcs toward the lantern,
        # then settles and glows there for the remainder of the scene.
        transfer = any(word in scene_words for word in ("placed","carrying","put"))
        if transfer:
            handoff = max(0.0, min(1.0, (progress - 0.22) / 0.62))
            handoff = handoff * handoff * (3 - 2 * handoff)
            start_x = dragon_x + 42
            end_x = lantern_x + 12
            star_x = int(start_x + (end_x - start_x) * handoff)
            start_y = dragon_y - 26
            end_y = 350 + bob
            star_y = int(start_y + (end_y - start_y) * handoff - 34 * math.sin(math.pi * handoff))
        else:
            star_x, star_y = lantern_x + 12, 350 + bob
        points=[]
        for i in range(10):
            a=-math.pi/2+i*math.pi/5
            r=18 if i%2==0 else 8
            points.append((star_x+math.cos(a)*r,star_y+math.sin(a)*r))
        star_pulse = 0.5 + 0.5 * math.sin(frame_index * 0.24)
        halo_radius = int(27 + 9 * star_pulse)
        draw.ellipse((star_x-halo_radius,star_y-halo_radius,star_x+halo_radius,star_y+halo_radius),outline=(255,225,130),width=3)
        draw.ellipse((star_x-31,star_y-31,star_x+31,star_y+31),fill=(255,225,130,70))
        draw.polygon(points,fill=(255,218,104),outline=(255,250,205))
        draw.ellipse((star_x-24,star_y-24,star_x+24,star_y+24),outline=(255,235,155),width=2)
        image = add_soft_glow(image, star_x, star_y, 105, (255, 207, 100), frame_index)
        draw = ImageDraw.Draw(image)
        for spark in range(8):
            angle = frame_index * 0.055 + spark * math.tau / 8
            radius = 39 + 5 * math.sin(frame_index * 0.12 + spark)
            sx = int(star_x + math.cos(angle) * radius)
            sy = int(star_y + math.sin(angle) * radius)
            spark_size = 2 + (spark % 2)
            draw.ellipse((sx-spark_size,sy-spark_size,sx+spark_size,sy+spark_size),fill=(255,247,190))
    if any(word in scene_words for word in ("laughed","happily","curl","home")):
        # A joyful reaction: floating hearts and sparkles around the reunited friends.
        for k in range(4):
            hx=650+int(math.sin(frame_index*.08+k*1.6)*22)
            hy=285-k*34-int((frame_index*.7+k*9)%18)
            draw.text((hx,hy),"♥",font=font(23,True),fill=(255,164,190))
        for k in range(6):
            sx=575+(k*37)%150
            sy=260+int(math.sin(frame_index*.1+k)*15)
            draw.ellipse((sx-3,sy-3,sx+3,sy+3),fill=(255,225,142))
    text=str(scene.get("text","A new adventure begins.")); title=str(scene.get("title","THE MESSAGE" if message_mode else f"Scene {scene_index+1}"))
    # Replace the oversized explanatory panel with a compact cinematic scene slug.
    # The narration and karaoke subtitles carry the story; the artwork gets the frame.
    slug = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    slug_draw = ImageDraw.Draw(slug)
    slug_draw.rounded_rectangle((34,28,310,72),radius=18,fill=(7,12,28,178),outline=(218,195,151,190),width=2)
    slug_draw.ellipse((48,42,62,56),fill=(255,211,125))
    slug_draw.text((76,37),title[:27].upper(),font=font(17,True),fill=(255,229,178))
    image = Image.alpha_composite(image.convert("RGBA"), slug).convert("RGB")
    draw = ImageDraw.Draw(image)
    # Small moving lights add life without rebuilding the detailed background.
    if scene_theme(scene) in ("forest","portal","wonder"):
        for particle in range(16):
            px=(particle*83+frame_index*(1+particle%3)*2)%WIDTH
            py=(particle*47+int(math.sin(frame_index*.035+particle)*12)+frame_index*(particle%2+1))%420
            pulse = 0.55 + 0.45 * math.sin(frame_index*.16 + particle*1.7)
            radius=2+(particle%3)+int(pulse*2)
            glow=(125,225,255) if scene_theme(scene)=="portal" else (255,218,137)
            draw.ellipse((px-radius*2,py-radius*2,px+radius*2,py+radius*2),outline=glow,width=1)
            draw.ellipse((px-radius,py-radius,px+radius,py+radius),fill=glow)
    if scene_theme(scene)=="portal":
        pulse=4+int((math.sin(frame_index*.12)+1)*3)
        draw.ellipse((370-pulse,165-pulse,590+pulse,405+pulse),outline=(105,225,255),width=2)
    if message_mode:
        draw.rounded_rectangle((350,414,610,448),radius=14,fill=(8,13,30),outline=(255,220,150),width=2)
        draw.text((480,431),"A STORY TO REMEMBER",font=font(16,True),fill=(255,220,150),anchor="mm")

    # Word-timed karaoke captions wrap into two centered lines when needed.
    spoken_caption = str(scene.get("narration") or scene.get("text") or "").strip()
    speech_seconds = float(scene.get("speech_duration", 0.0))
    if spoken_caption and speech_seconds > 0:
        caption_words = spoken_caption.split()
        elapsed_s = frame_index / FPS
        active_word = min(len(caption_words) - 1, int(elapsed_s / speech_seconds * len(caption_words)))
        group_start = (active_word // 7) * 7
        visible_words = caption_words[group_start:group_start + 7]
        caption_font = font(20, True)
        gap = 10
        max_line_width = WIDTH - 112
        lines = []
        current_line = []
        current_width = 0
        for word_offset, word in enumerate(visible_words):
            word_width = draw.textbbox((0, 0), word, font=caption_font)[2]
            needed = word_width if not current_line else word_width + gap
            if current_line and current_width + needed > max_line_width and len(lines) < 1:
                lines.append(current_line)
                current_line = [(word, word_width, group_start + word_offset)]
                current_width = word_width
            else:
                current_line.append((word, word_width, group_start + word_offset))
                current_width += needed
        if current_line:
            lines.append(current_line)
        panel_top = 448 if len(lines) > 1 else 462
        draw.rounded_rectangle((30, panel_top, WIDTH - 30, 530), radius=17,
                               fill=(5, 9, 22), outline=(125, 145, 185), width=2)
        for line_index, line_words in enumerate(lines[:2]):
            line_width = sum(item[1] for item in line_words) + gap * (len(line_words) - 1)
            cursor_x = (WIDTH - line_width) // 2
            y = 458 + line_index * 34
            for word, word_width, word_index in line_words:
                if word_index == active_word:
                    draw.rounded_rectangle((cursor_x - 5, y - 3, cursor_x + word_width + 5, y + 25),
                                           radius=7, fill=(112, 83, 39))
                    color = (255, 226, 145)
                else:
                    color = (239, 243, 255)
                draw.text((cursor_x, y), word, font=caption_font, fill=color)
                cursor_x += word_width + gap
    # Gentle cinematic camera movement: zooms build attention while a small pan
    # follows the character in side shots. Crop bounds stay inside the frame.
    zoom_start, zoom_end = {
        "wide": (1.00, 1.07),
        "side": (1.02, 1.12),
        "close": (1.10, 1.18),
        "first-person": (1.00, 1.05),
    }.get(camera, (1.00, 1.07))
    zoom = zoom_start + (zoom_end - zoom_start) * progress
    crop_w, crop_h = int(WIDTH / zoom), int(HEIGHT / zoom)
    pan_x = int((motion_progress - 0.5) * 58) if camera == "side" else 0
    shake = 0
    if any(w in scene_words for w in ("storm", "thunder", "lightning")):
        shake = int(3 * math.sin(frame_index * 1.7))
    if any(w in scene_words for w in ("burst into light", "doorway burst", "opened")):
        impact = max(0.0, 1.0 - progress * 5.5)
        shake += int(7 * impact * math.sin(frame_index * 2.8))
    center_x = max(crop_w // 2, min(WIDTH - crop_w // 2, WIDTH // 2 + pan_x + shake))
    left = center_x - crop_w // 2
    top = max(0, min(HEIGHT - crop_h, (HEIGHT - crop_h) // 2 + shake // 2))
    image = image.crop((left, top, left + crop_w, top + crop_h)).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    return image


def scene_camera(scene, scene_index):
    """Pick a shot that supports the story beat unless the scene sets one explicitly."""
    requested = str(scene.get("camera", "")).lower().strip()
    if requested in ("wide", "side", "close", "first-person"):
        return requested
    words = (str(scene.get("title", "")) + " " +
             str(scene.get("text", "")) + " " +
             str(scene.get("narration", ""))).lower()
    if any(w in words for w in ("touched the ancient", "faced her fear", "took a breath", "whispered", "said")):
        return "close"
    if any(w in words for w in ("followed", "between towering trees", "pointing deeper", "walked", "journey")):
        return "side"
    if any(w in words for w in ("village", "spread through the clouds", "guiding every lost traveler", "never went out", "home")):
        return "wide"
    if any(w in words for w in ("heard a tiny bell", "your view", "calling for help")):
        return "first-person"
    return ("wide", "side", "close", "first-person")[scene_index % 4]


def scene_voice_tone(scene, fallback="calm"):
    """Choose a gentle acting tone per scene; explicit scene settings take priority."""
    requested = str(scene.get("voice_tone", "")).lower().strip()
    if requested in TONE_OPTIONS:
        return requested
    words = (str(scene.get("title", "")) + " " +
             str(scene.get("text", "")) + " " +
             str(scene.get("narration", ""))).lower()
    if any(w in words for w in ("shivering", "afraid", "worried", "lost", "dark forest", "storm", "rain")):
        return "sad"
    if any(w in words for w in ("thunder", "suddenly", "tumbled", "burst into light", "doorway burst")):
        return "dramatic"
    if any(w in words for w in ("bravery", "took a breath", "faced her fear", "stepped forward", "ancient symbol")):
        return "dramatic"
    if any(w in words for w in ("laughed", "warm light", "guiding", "home", "never went out", "cheered")):
        return "excited"
    return fallback if fallback in TONE_OPTIONS else "calm"


def make_narration(scenes, tone, enabled):
    for scene in scenes:
        scene["speech_duration"] = 0.0
    if not enabled: return None
    speaker=shutil.which("espeak-ng") or shutil.which("espeak")
    if not speaker: print("Narration unavailable; espeak not installed."); return None
    folder=Path("output/narration"); folder.mkdir(parents=True,exist_ok=True); parts=[]
    for i,scene in enumerate(scenes):
        spoken=str(scene.get("narration") or scene.get("text") or "").strip()
        if not spoken: continue
        wav=folder/f"voice_{i:03d}.wav"
        acting_tone = scene_voice_tone(scene, tone)
        subprocess.run([speaker,*TONE_OPTIONS[acting_tone],"-w",str(wav),spoken[:1600]],check=True)
        with wave.open(str(wav),"rb") as audio: seconds=audio.getnframes()/audio.getframerate()
        scene["speech_duration"] = seconds
        scene["duration"]=max(float(scene.get("duration",DEFAULT_DURATION)),seconds+0.35)
        segment=folder/f"segment_{i:03d}.wav"
        subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(wav),"-af",f"apad,atrim=0:{scene['duration']},asetpts=PTS-STARTPTS","-ar","22050","-ac","1",str(segment)],check=True)
        parts.append(segment)
    if not parts: return None
    listing=folder/"concat.txt"; listing.write_text("".join(f"file '{p.resolve()}'\n" for p in parts),encoding="utf-8")
    result=Path("output/narration.wav")
    subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",str(listing),"-c:a","pcm_s16le",str(result)],check=True)
    return result


def make_ambient_audio(duration, scenes):
    """Create a quiet, original fantasy-style musical bed with occasional chimes."""
    sample_rate = 22050
    total_samples = max(1, int(duration * sample_rate))
    samples = array("h")
    chord_progression = [
        (196.00, 246.94, 293.66),  # G
        (174.61, 220.00, 261.63),  # F
        (146.83, 196.00, 246.94),  # D minor color
        (164.81, 207.65, 246.94),  # E minor color
    ]
    for i in range(total_samples):
        t = i / sample_rate
        chord = chord_progression[int(t // 8) % len(chord_progression)]
        # Soft, slowly breathing pad; low enough to keep speech clear.
        pad = sum(math.sin(2 * math.pi * hz * t) for hz in chord) / 3
        swell = 0.72 + 0.28 * math.sin(2 * math.pi * t / 9)
        bell_phase = t % 6.0
        bell = 0.0
        if bell_phase < 1.4:
            envelope = math.exp(-3.2 * bell_phase)
            bell = envelope * (
                math.sin(2 * math.pi * 587.33 * t)
                + 0.45 * math.sin(2 * math.pi * 880.00 * t)
            ) * 0.12
        # Scene-timed original sound cues: airy rain, portal shimmer, and star chime.
        elapsed = 0.0
        effect = 0.0
        for scene in scenes:
            scene_duration = max(1.0, float(scene.get("duration", DEFAULT_DURATION)))
            if elapsed <= t < elapsed + scene_duration:
                words = (str(scene.get("title", "")) + " " + str(scene.get("text", ""))).lower()
                local_t = t - elapsed
                if any(w in words for w in ("storm", "rain")):
                    noise = math.sin(2*math.pi*1733*t) * math.sin(2*math.pi*37*t)
                    effect += noise * 0.018
                    # A soft rolling thunder rumble follows the lightning-like storm beats.
                    rumble_phase = local_t % 4.0
                    rumble_env = math.exp(-1.25 * rumble_phase)
                    rumble = math.sin(2*math.pi*48*t) + 0.45*math.sin(2*math.pi*71*t)
                    effect += rumble * rumble_env * 0.018
                if any(w in words for w in ("portal", "doorway", "ancient symbol")):
                    swell_fx = math.exp(-2.0 * (local_t % 3.8))
                    effect += swell_fx * (math.sin(2*math.pi*740*t) + 0.5*math.sin(2*math.pi*988*t)) * 0.025
                if any(w in words for w in ("star", "glowed", "warm light")) and local_t < 1.8:
                    chime_env = math.exp(-2.8 * local_t)
                    effect += chime_env * math.sin(2*math.pi*1174.66*t) * 0.045
                break
            elapsed += scene_duration
        # Fade soundtrack in and out to avoid abrupt starts or endings.
        fade_in = min(1.0, t / 2.0)
        fade_out = min(1.0, max(0.0, (duration - t) / 2.5))
        # Mix the scene-specific effects into the soundtrack as well as the music.
        # Keep them subtle so the narration remains easy to understand.
        value = (pad * 0.035 * swell + bell * 0.035 + effect) * fade_in * fade_out
        samples.append(max(-32767, min(32767, int(value * 32767))))
    path = Path("output/ambient-music.wav")
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(samples.tobytes())
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="output/story-video.mp4")
    parser.add_argument("--message", default=os.environ.get("STORY_MESSAGE", ""))
    parser.add_argument("--voice-tone", choices=sorted(TONE_OPTIONS), default=(os.environ.get("VOICE_TONE") or "calm"))
    parser.add_argument("--narration", choices=["yes", "no"], default=(os.environ.get("NARRATION") or "yes"))
    args = parser.parse_args()

    scenes = read_scenes()
    if not scenes:
        raise SystemExit("No scenes found. Add story paragraphs to video/story.txt.")

    message=args.message.strip()
    if message: scenes.append({"title":"The Message","text":message,"narration":message,"duration":5,"expression":"hopeful","camera":"close","message_scene":True})

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg was not found on this runner.")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path("output/frames")
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True)

    narration=make_narration(scenes,args.voice_tone,args.narration=="yes")
    frame_number = 0
    previous_scene_frame = None
    for scene_index, scene in enumerate(scenes):
        duration = max(1, float(scene.get("duration", DEFAULT_DURATION)))
        scene_frames = int(duration * FPS)
        transition_frames = min(18, max(1, scene_frames // 4))
        last_scene_frame = None
        for local_frame in range(scene_frames):
            frame = draw_scene(local_frame, scene_index, scene, scene_frames, bool(scene.get("message_scene")))
            last_scene_frame = frame.copy()
            # Blend scenes together instead of fading to black at every cut.
            if previous_scene_frame is not None and local_frame < transition_frames:
                alpha = (local_frame + 1) / transition_frames
                frame = Image.blend(previous_scene_frame, frame, alpha)
            elif scene_index == 0 and local_frame < transition_frames:
                alpha = (local_frame + 1) / transition_frames
                frame = Image.blend(Image.new("RGB", (WIDTH, HEIGHT), (5, 8, 22)), frame, alpha)
            # A short final fade gives the ending a deliberate finish.
            if scene_index == len(scenes) - 1 and local_frame >= scene_frames - transition_frames:
                alpha = (scene_frames - local_frame) / transition_frames
                frame = Image.blend(frame, Image.new("RGB", (WIDTH, HEIGHT), (5, 8, 22)), alpha)
            frame.save(temp_dir / f"frame_{frame_number:06d}.png")
            frame_number += 1
        previous_scene_frame = last_scene_frame

    total_duration = frame_number / FPS
    ambient = make_ambient_audio(total_duration, scenes)
    command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-framerate", str(FPS), "-i", str(temp_dir / "frame_%06d.png")]
    if narration:
        command += ["-i", str(narration), "-i", str(ambient),
                    "-filter_complex", "[2:a][1:a]sidechaincompress=threshold=0.025:ratio=8:attack=25:release=420[ducked];[1:a][ducked]amix=inputs=2:duration=longest:dropout_transition=2:weights='1 0.42',alimiter=limit=0.92[aout]",
                    "-map", "0:v:0", "-map", "[aout]", "-c:a", "aac", "-b:a", "160k"]
    else:
        command += ["-i", str(ambient), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k"]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    subprocess.run(command, check=True)
    shutil.rmtree(temp_dir, ignore_errors=True)
    print(f"Video created: {output} ({frame_number / FPS:.1f} seconds)")


if __name__ == "__main__":
    main()
