"""Compose actual generated B-roll with exact local factual overlays and bilingual speech."""
from decimal import Decimal
from fractions import Fraction
import json
import math
from pathlib import Path
import shutil
import tempfile
import wave

from PIL import Image, ImageDraw
from . import video as v
from .omni import MAX_VIDEO


def source_metadata(ffprobe, path):
    path = Path(path)
    if path.is_symlink() or not 12 <= path.stat().st_size <= MAX_VIDEO:
        raise ValueError("Invalid generated video size.")
    with path.open("rb") as stream:
        if stream.read(8)[4:8] != b"ftyp":
            raise ValueError("Generated footage is not an MP4.")
    info = json.loads(v._call([ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
        "-show_streams", "-show_format", "-of", "json", str(path)], timeout=20, capture=True))
    streams = info["streams"]
    videos = [s for s in streams if s["codec_type"] == "video"]
    length = float(info["format"]["duration"])
    if (len(videos) != 1 or len(streams) > 3 or not math.isfinite(length) or not 13 <= length <= 17):
        raise ValueError("Generated footage duration or stream count invalid.")
    width, height = int(videos[0]["width"]), int(videos[0]["height"])
    if not (360 <= width <= 1080 and 640 <= height <= 1920 and abs(width/height-9/16) < .05):
        raise ValueError("Generated footage is not a supported portrait clip.")
    if videos[0]["codec_name"] not in ("h264", "hevc", "av1"):
        raise ValueError("Generated footage codec invalid.")
    return length


def normalize_source(raw, output, ffmpeg, ffprobe):
    """Decode private inline bytes then discard all provider audio and metadata."""
    output = Path(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        temp = Path(folder)
        raw_path, normalized = temp / "incoming.mp4", temp / "normalized.mp4"
        raw_path.write_bytes(raw)
        length = source_metadata(ffprobe, raw_path)
        v._call([ffmpeg, "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file,pipe",
            "-i", str(raw_path), "-map", "0:v:0", "-an", "-sn", "-dn", "-map_metadata", "-1",
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps=24",
            "-t", str(min(length, 15)), "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-threads", "2",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(normalized)], timeout=150)
        source_metadata(ffprobe, normalized)
        normalized.replace(output)
    return {"sha256": v.sha256(output), "size": output.stat().st_size}


def overlay(path, title, text, amount, lang, index):
    img = Image.new("RGBA", (v.WIDTH, v.HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    right = lang == "ur"

    def label(value, y, size, color, max_lines, language=lang, min_size=20):
        while size >= min_size:
            font = v._text_font(language, size)
            try:
                wrapped = v._wrap(d, value, font, 590, language).splitlines()
            except ValueError:
                wrapped = []
            if wrapped and len(wrapped) <= max_lines:
                for i, line in enumerate(wrapped):
                    v._draw_text(d, (360, y + i * (size + 9)), line, font, language, fill=color, anchor="mt")
                return
            size -= 2
        raise ValueError("Overlay text cannot fit the safe area.")

    # High contrast translucent cards leave the central generated footage visible.
    d.rounded_rectangle((28, 42, 692, 265), 28, fill=(15, 49, 43, 218))
    label("CareGrid", 62, 33, "#FFFFFF", 1, "en")
    label(title, 118, 39, "#FFFFFF", 2)
    label("AI-generated illustration" if not right else "مصنوعی ذہانت سے تیار کردہ منظر",
          220, 22, "#D4F3E3", 1)
    d.rounded_rectangle((28, 884, 692, 1220), 28, fill=(15, 49, 43, 234))
    label("Verified funding gap" if not right else "تصدیق شدہ مالی کمی", 914, 28, "#D4F3E3", 2)
    label(f"PKR {amount:,.2f}", 970, 44, "#FFFFFF", 1, "en", 30)
    label(text, 1045, 31, "#FFFFFF", 3)
    for i in range(3):
        d.rounded_rectangle((76+i*192, 1188, 252+i*192, 1195), 4,
                            fill="#8EE4BD" if i <= index else "#3A675B")
    img.save(path)


def render_language(work, out, lang, language, amount, footage, source_duration, ffmpeg, ffprobe, tts, narrate):
    phrases = language["narration"]
    if len(phrases) != 3:
        raise ValueError("Exactly three story beats required.")
    total, audio_chunks, subtitles, rate = 0, [], [], None
    segment = source_duration / 3
    for i, phrase in enumerate(phrases):
        overlay_path, wav = work / f"overlay{i}.png", work / f"narration{i}.wav"
        overlay(overlay_path, language["headline"], phrase, amount, lang, i)
        narrate(tts, phrase, lang, wav)
        with wave.open(str(wav), "rb") as w:
            if (w.getnchannels() != 1 or w.getsampwidth() != 2 or not 8000 <= w.getframerate() <= 48000
                    or (rate is not None and rate != w.getframerate()) or not 0 < w.getnframes() <= w.getframerate() * 20):
                raise ValueError("Narration audio failed validation.")
            rate = w.getframerate()
            audio = w.readframes(w.getnframes())
        if not audio or not any(audio):
            raise ValueError("Narration is silent.")
        frames = max(120, math.ceil((len(audio) / 2 / rate + .35) * v.FPS))
        if total + frames > 60 * v.FPS:
            raise ValueError("Professional reel exceeds duration budget.")
        samples = round(Fraction((total + frames) * rate, v.FPS)) - round(Fraction(total * rate, v.FPS))
        audio_chunks.append(audio + bytes(max(0, samples * 2 - len(audio))))
        subtitles.append(f"{i+1}\n{v._stamp(total)} --> {v._stamp(total+frames)}\n{phrase}\n")
        total += frames
        duration = frames / v.FPS
        filters = (f"[0:v]trim=duration={segment:.6f},setpts=(PTS-STARTPTS)*{duration/segment:.6f},"
                   "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps=24,"
                   f"tpad=stop_mode=clone:stop_duration={duration:.3f}[base];[base][1:v]overlay=0:0:format=auto[v]")
        v._call([ffmpeg, "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file,pipe",
            "-ss", f"{i*segment:.6f}", "-i", str(footage), "-loop", "1", "-framerate", "24", "-i", str(overlay_path),
            "-filter_complex_threads", "1", "-filter_complex", filters,
            "-map", "[v]", "-an", "-frames:v", str(frames), "-c:v", "libx264",
            "-preset", "fast", "-crf", "22", "-threads", "2", "-pix_fmt", "yuv420p", str(work / f"clip{i}.mp4")], timeout=160)
    with wave.open(str(work / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        for chunk in audio_chunks:
            w.writeframes(chunk)
    listing = work / "clips.txt"
    listing.write_text("".join(f"file 'clip{i}.mp4'\n" for i in range(3)), encoding="ascii")
    target = out / f"{lang}.mp4"
    v._call([ffmpeg, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", str(listing),
        "-i", str(work / "voice.wav"), "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-threads", "2", "-movflags", "+faststart", str(target)], timeout=120)
    captions, thumbnail = out / f"{lang}.srt", out / f"{lang}.png"
    captions.write_text("\n".join(subtitles), encoding="utf-8")
    v._call([ffmpeg, "-nostdin", "-v", "error", "-y", "-ss", "0.5", "-i", str(target),
             "-frames:v", "1", "-threads", "2", str(thumbnail)], timeout=30)
    return {"duration": v._verify(ffprobe, target, total / v.FPS), "scenes": 3,
            "storyboard": phrases, "files": {p.name: {"sha256": v.sha256(p), "size": p.stat().st_size}
                                            for p in (target, captions, thumbnail)}}


def render_bundle(destination, plan, amount, footage, *, tools=None, narrate=v._narrate):
    destination, footage = Path(destination), Path(footage)
    amount = Decimal(str(amount))
    if not amount.is_finite() or not 0 < amount <= Decimal("9999999999.99") or amount != amount.quantize(Decimal(".01")):
        raise ValueError("Invalid verified shortfall.")
    ffmpeg, ffprobe, tts = tools or v.check_tools()
    source_duration = source_metadata(ffprobe, footage)
    destination.mkdir(mode=0o700, exist_ok=False)
    try:
        languages = {}
        with tempfile.TemporaryDirectory(dir=destination) as folder:
            for lang in v.LANGS:
                work = Path(folder) / lang
                work.mkdir()
                languages[lang] = render_language(work, destination, lang, plan["languages"][lang],
                    amount, footage, source_duration, ffmpeg, ffprobe, tts, narrate)
        return {"renderer": "gemini-omni-ffmpeg-v1", "presentation": "publication_candidate_v1",
                "width": v.WIDTH, "height": v.HEIGHT, "fps": v.FPS, "languages": languages,
                "review_required": True, "publication_authorized": False, "ai_generated_illustration": True}
    except BaseException:
        shutil.rmtree(destination, ignore_errors=True)
        raise
