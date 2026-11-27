#!/usr/bin/env python3
"""
Generates 10 studio-quality neural voiceover narration clips using edge-tts
(en-US-AndrewNeural), measures exact durations with ffprobe, stitches the
master audio track with clean breathing pauses, and exports video/tmp/timeline.json.
"""

import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(ROOT, "video", "tmp")
os.makedirs(TMP, exist_ok=True)

VOICE = "en-US-AndrewNeural"
RATE = "+3%"

SCENES = [
    {
        "id": "s01_intro",
        "title": "2.5 Million Games of Blokus",
        "eyebrow": "SIMULATION RESEARCH · 4-PLAYER STANDARD RULES",
        "lead_in": 0.4,
        "pad_after": 0.65,
        "text": (
            "How do you actually win at four-player Blokus? "
            "We simulated two and a half million games to find out. "
            "Here is the ideal strategy—explained simply, from your very first opener to the final square."
        ),
    },
    {
        "id": "s02_sizing",
        "title": "Rule 1: Play Big Pieces First",
        "eyebrow": "PIECE SIZING · −15.2% WIN RATE IF IGNORED",
        "lead_in": 0.35,
        "pad_after": 0.6,
        "text": (
            "First, remember the core Blokus rule: your own pieces can only touch corner to corner, never along flat edges. "
            "Every open corner is a lifeline. "
            "So always play your largest five-square pieces early, and save your tiny one- and two-square pieces for last. "
            "Opening with the two-square domino drops your win rate to just five percent."
        ),
    },
    {
        "id": "s03_openers",
        "title": "The Best Opener: W → F → X → U",
        "eyebrow": "OPENING (TURNS 1–5) · SPRINT DIAGONALLY OFF THE WALLS",
        "lead_in": 0.35,
        "pad_after": 0.7,
        "text": (
            "So what are the best opening moves? Across forty thousand elite games, the winning start is a diagonal sprint straight into the center, staying off the outer walls. "
            "Play W on turn one, F on turn two, then clear the bulky X shape on turn three while the center is still wide open, and anchor U on turn four. "
            "That gives you fifteen open corners while banking your empty home corner for the endgame."
        ),
    },
    {
        "id": "s04_corners",
        "title": "Multiply Your Corners — Don't Self-Bridge",
        "eyebrow": "CORNER MULTIPLICATION · −8.1% WIN RATE IF IGNORED",
        "lead_in": 0.35,
        "pad_after": 0.6,
        "text": (
            "As the midgame begins, protect your corner count. "
            "Avoid bridging two of your own branches together—it silently destroys your own expansion squares. "
            "Instead, angle each piece outward so your open corners keep multiplying across the board."
        ),
    },
    {
        "id": "s05_cutoff",
        "title": "The #1 Edge: The 1-Round Cut-Off Check",
        "eyebrow": "EVERY TURN · +25.1% WIN RATE & 3× MORE FULL CLEARS",
        "lead_in": 0.35,
        "pad_after": 0.7,
        "text": (
            "Now for the single biggest edge in all of Blokus, worth an extra twenty-five percent win rate. "
            "Before you drop a piece, pause and ask one question: does this leave me relying on just one exposed corner? "
            "If an opponent can cover it next turn, you are locked out for good. "
            "Instead, pick the move that forks into two separated lanes—so even when they block one, you break free."
        ),
    },
    {
        "id": "s06_defense",
        "title": "Choke Corners & Seal Enemy Borders",
        "eyebrow": "MIDGAME (TURNS 6–12) · INDIRECT DENIAL & PRIVATE POCKETS",
        "lead_in": 0.35,
        "pad_after": 0.65,
        "text": (
            "In the midgame, squeeze your opponents on two fronts. "
            "Even when you can't land directly on an enemy corner, placing squares right next to it starves the gap so their big pieces can't fit. "
            "And remember: pressing flat edge to edge against opponents is completely legal—use it to wall off quiet private pockets for yourself."
        ),
    },
    {
        "id": "s07_traps",
        "title": "Beware the Hidden Stranding Traps",
        "eyebrow": "PIECE TELEMETRY · CLEAR O4 AND STRAIGHT BARS EARLY",
        "lead_in": 0.35,
        "pad_after": 0.65,
        "text": (
            "Here is a major surprise from our simulations: the two-by-two square, O4, gets stranded unplaced in seventy-five percent of games, "
            "and rigid straight bars get stranded half the time. "
            "Don't leave them behind flexible pieces—slot O4 and your straight bars around turns ten to thirteen as soon as a clean pocket opens."
        ),
    },
    {
        "id": "s08_leader",
        "title": "Endgame: Hunt the 1st-Place Leader",
        "eyebrow": "ENDGAME (TURNS 13–21) · TARGETED BLOCKING SPIKES 6×",
        "lead_in": 0.35,
        "pad_after": 0.65,
        "text": (
            "Once the center locks up, shift into hunter mode. "
            "Count which active opponent has the fewest squares left, and directly cover the first-place leader's corners. "
            "Blocking the player in fourth place only hands victory to first—and never waste moves on anyone who has already passed."
        ),
    },
    {
        "id": "s09_retreat",
        "title": "Retreat Home & Drop I1 Dead Last",
        "eyebrow": "PHASE INVERSION · CASH IN YOUR BANK FOR +20",
        "lead_in": 0.35,
        "pad_after": 0.7,
        "text": (
            "Finally, reverse direction. Retreat back into the empty home quadrant you preserved during the opening, "
            "cash in your remaining pieces unopposed, play your two-square domino second to last, "
            "and drop your single-square monomino dead last to lock in the rare twenty-point perfect finish."
        ),
    },
    {
        "id": "s10_recap",
        "title": "The Winning Blokus Playbook",
        "eyebrow": "QUICK REFERENCE · EXPLORE INTERACTIVELY AT TODD.SH/BLOKUS",
        "lead_in": 0.35,
        "pad_after": 1.1,
        "text": (
            "To recap: open diagonally with W, F, X, and U off the walls; "
            "clear O4 and straight bars midgame; check one move ahead for cut-offs; "
            "hunt the first-place leader; and retreat home to finish with I1 last. "
            "Explore all the interactive boards and data at todd dot s h slash blokus."
        ),
    },
]


def synth_scene(sc):
    mp3 = os.path.join(TMP, f"{sc['id']}.mp3")
    wav = os.path.join(TMP, f"{sc['id']}.wav")
    cmd = [
        "uvx", "edge-tts",
        "--voice", VOICE,
        "--rate", RATE,
        "--text", sc["text"],
        "--write-media", mp3,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Measure raw speech duration
    dur_str = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", mp3
    ]).decode().strip()
    speech_dur = float(dur_str)

    # Convert to uniform 48kHz stereo WAV with lead_in and pad_after silence
    lead_ms = int(round(sc["lead_in"] * 1000))
    total_dur = sc["lead_in"] + speech_dur + sc["pad_after"]
    subprocess.run([
        "ffmpeg", "-y", "-i", mp3,
        "-af", f"adelay={lead_ms}|{lead_ms},apad=whole_dur={total_dur:.3f},loudnorm=I=-16:TP=-1.5:LRA=11",
        "-ar", "48000", "-ac", "2", wav
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return sc["id"], speech_dur, total_dur, wav


def main():
    print(f"Synthesizing {len(SCENES)} voiceover scenes with {VOICE}...")
    results = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for sid, sdur, tdur, wav in ex.map(synth_scene, SCENES):
            results[sid] = (sdur, tdur, wav)
            print(f"  {sid}: speech={sdur:.2f}s, scene_total={tdur:.2f}s")

    # Build concat list and timeline JSON
    concat_path = os.path.join(TMP, "audio_concat.txt")
    timeline = []
    t_cursor = 0.0
    with open(concat_path, "w") as cf:
        for sc in SCENES:
            sdur, tdur, wav = results[sc["id"]]
            cf.write(f"file '{wav}'\n")
            timeline.append({
                "id": sc["id"],
                "title": sc["title"],
                "eyebrow": sc["eyebrow"],
                "text": sc["text"],
                "start": round(t_cursor, 4),
                "duration": round(tdur, 4),
                "speech_start": round(sc["lead_in"], 4),
                "speech_duration": round(sdur, 4),
            })
            t_cursor += tdur

    master_wav = os.path.join(TMP, "narration_master.wav")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_path,
        "-c", "copy", master_wav
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    tl_path = os.path.join(TMP, "timeline.json")
    with open(tl_path, "w") as f:
        json.dump({"total_duration": round(t_cursor, 4), "scenes": timeline}, f, indent=2)

    print(f"Master narration ready: {master_wav} (total {t_cursor:.2f}s)")


if __name__ == "__main__":
    main()
