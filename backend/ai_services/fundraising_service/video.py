"""Private CPU-only draft-video production: original typography, TTS, SRT, MP4."""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from PIL import Image, ImageDraw, ImageFont, features
from .contracts import validate_content

WIDTH, HEIGHT, FPS = 720, 1280, 24
MAX_SECONDS, MAX_SCENES, MAX_BYTES = 150, 18, 80 * 1024 * 1024
LANGS = ("en", "ur")


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def executable(env, name, alternatives=()):
    configured = os.getenv(env)
    if configured:
        found = shutil.which(configured)
        if found:
            return found
        raise ValueError("Configured media executable missing.")
    for candidate in (name, *alternatives):
        found = shutil.which(candidate)
        if found:
            return found
    # winget MSI often installs eSpeak NG outside PATH.
    if os.name == "nt" and name == "espeak-ng":
        for base in ("ProgramFiles", "ProgramFiles(x86)"):
            candidate = Path(os.getenv(base, "C:/Program Files")) / "eSpeak NG" / "espeak-ng.exe"
            if candidate.is_file():
                return str(candidate)
    raise ValueError("Required media executable not installed: " + name)


def font_file(language):
    env = "CAREGRID_VIDEO_FONT_UR" if language == "ur" else "CAREGRID_VIDEO_FONT_EN"
    candidates = [os.getenv(env), "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                  str(Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf")]
    if language == "en" or not features.check("raqm"):
        candidates[1], candidates[2] = candidates[2], candidates[1]
    for item in candidates:
        if item and Path(item).is_file():
            return item
    raise ValueError("A suitable font is required: " + env)


def _text_font(language, size):
    layout = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
    return ImageFont.truetype(font_file(language), size, layout_engine=layout)


def _display_text(text, language):
    """Return display text and kwargs for the active layout engine.

    Keep source script and SRT in logical order. Only reshape the text sent
    to Pillow's BASIC renderer; never reshape narration or saved scripts.
    """
    if features.check("raqm"):
        return text, {"direction": "rtl" if language == "ur" else "ltr"}
    if language == "ur":
        try:
            from arabic_reshaper import ArabicReshaper
            from bidi.algorithm import get_display
        except ImportError as exc:
            raise ValueError("Urdu fallback requires arabic-reshaper and python-bidi.") from exc
        reshaper = ArabicReshaper(configuration={
            "delete_harakat": False,
            "shift_harakat_position": True,
        })
        return get_display(reshaper.reshape(text), base_dir="R"), {}
    return text, {}


def _text_width(draw, text, font, language):
    displayed, kwargs = _display_text(text, language)
    return draw.textlength(displayed, font=font, **kwargs)


def _draw_text(draw, position, text, font, language, **kwargs):
    displayed, layout = _display_text(text, language)
    draw.text(position, displayed, font=font, **layout, **kwargs)


def check_tools():
    # Exercise actual shaping and drawing, including BASIC on Windows.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(prefix="caregrid-urdu-") as folder:
        for lang, sample in (("en", "CareGrid"), ("ur", "ضروری فلاحی خدمات کی مدد کریں۔")):
            _frame(Path(folder) / (lang + ".png"), sample, sample, Decimal("1234.00"), lang, 0, 1)
    ffmpeg = executable("CAREGRID_FFMPEG", "ffmpeg")
    ffprobe = executable("CAREGRID_FFPROBE", "ffprobe")
    tts = executable("CAREGRID_ESPEAK", "espeak-ng")
    # Voice listing must include installed Urdu language.
    voices = subprocess.run([tts, "--voices=ur"], check=True, capture_output=True, timeout=15).stdout.decode(errors="replace")
    if not any(line.split()[1:2] == ["ur"] or (len(line.split()) > 1 and line.split()[1].startswith("ur-")) for line in voices.splitlines()[1:]):
        raise ValueError("eSpeak NG Urdu voice is not installed.")
    return ffmpeg, ffprobe, tts


def _call(args, *, timeout=90, data=None, capture=False):
    # No shell, no URL inputs, no arbitrary extra FFmpeg arguments.
    return subprocess.run(args, input=data, capture_output=True, check=True, timeout=timeout).stdout if capture else subprocess.run(args, input=data, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=timeout)


def _split(text, max_chars=105):
    """Preserve the entire script; never truncate text to fit a scene."""
    words = text.split()
    if not words or any(len(word) > max_chars for word in words):
        raise ValueError("Script contains an unrenderable word.")
    chunks, current = [], ""
    for word in words:
        if len(current) + len(word) + 1 > max_chars:
            chunks.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        chunks.append(current)
    if not 1 <= len(chunks) <= MAX_SCENES:
        raise ValueError("Script exceeds scene budget.")
    return chunks


def _wrap(draw, text, font, max_width, lang):
    lines, current = [], ""
    for word in text.split():
        candidate = (current + " " + word).strip()
        if _text_width(draw, candidate, font, lang) > max_width:
            if not current or _text_width(draw, word, font, lang) > max_width:
                raise ValueError("A word cannot fit the frame.")
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return "\n".join(lines)


def _frame(path, title, text, amount, lang, index, total):
    img = Image.new("RGB", (WIDTH, HEIGHT), "#123D35")
    d = ImageDraw.Draw(img)
    def label(y, value, size, color, max_lines):
        f = _text_font(lang, size)
        wrapped = _wrap(d, value, f, 600, lang)
        if len(wrapped.splitlines()) > max_lines:
            raise ValueError("Caption or headline cannot fit a frame.")
        for line_no, line in enumerate(wrapped.splitlines()):
            _draw_text(d, (WIDTH // 2, y + line_no * (size + 14)), line, f, lang,
                       fill=color, anchor="mt")
    d.rounded_rectangle((32, 32, 688, 1248), 32, fill="#F5F8F4")
    _draw_text(d, (360, 78), "CareGrid", _text_font("en", 42), "en", fill="#123D35", anchor="mt")
    label(155, "Community welfare campaign" if lang == "en" else "اجتماعی فلاحی مہم", 25, "#8A4836", 2)
    label(255, title, 39, "#123D35", 4)
    d.rounded_rectangle((65, 510, 655, 680), 22, fill="#176B56")
    label(535, "Verified shortfall" if lang == "en" else "تصدیق شدہ مالی کمی", 28, "white", 2)
    # Monetary label is always LTR, sourced from verified DB facts.
    _draw_text(d, (360, 622), f"PKR {amount:,.2f}", _text_font("en", 45), "en",
               fill="white", anchor="mm")
    label(775, text, 33, "#123D35", 7)
    d.rounded_rectangle((70, 1160, 650, 1174), 7, fill="#D6E5DA")
    d.rounded_rectangle((70, 1160, 70 + 580 * (index + 1) / total, 1174), 7, fill="#176B56")
    label(1190, "Verify details with the NGO" if lang == "en" else "تفصیلات ادارے سے تصدیق کریں", 22, "#365D54", 1)
    img.save(path)


def _narrate(tts, text, lang, path):
    # Pass text through stdin (not shell arguments or filenames).
    _call([tts, "--stdin", "-b", "1", "-v", lang, "-s", "155", "-w", str(path)],
          data=text.encode("utf-8"), timeout=30)


def _stamp(frames):
    ms = round(Fraction(frames * 1000, FPS))
    seconds, millis = divmod(ms, 1000)
    minutes, sec = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours:02}:{minute:02}:{sec:02},{millis:03}"


def _verify(ffprobe, path, expected):
    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Video size outside budget.")
    raw = _call([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                timeout=20, capture=True)
    data = json.loads(raw)
    v = [s for s in data["streams"] if s["codec_type"] == "video"]
    a = [s for s in data["streams"] if s["codec_type"] == "audio"]
    duration = float(data["format"]["duration"])
    if (len(v) != 1 or len(a) != 1 or (v[0]["width"], v[0]["height"]) != (WIDTH, HEIGHT)
            or v[0]["codec_name"] != "h264" or a[0]["codec_name"] != "aac"
            or not math.isfinite(duration) or not 1 <= duration <= MAX_SECONDS + 1
            or abs(duration - expected) > 0.5):
        raise ValueError("Video failed playback metadata validation.")
    return round(duration, 3)


def render_language(work, out, lang, title, script, amount, ffmpeg, ffprobe, tts, narrate=_narrate):
    chunks = _split(script)
    frames_total, subtitles, audio_chunks, rate = 0, [], [], None
    for i, chunk in enumerate(chunks):
        png, wav = work / f"scene{i:02}.png", work / f"scene{i:02}.wav"
        _frame(png, title, chunk, amount, lang, i, len(chunks))
        narrate(tts, chunk, lang, wav)
        with wave.open(str(wav), "rb") as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or not 8000 <= w.getframerate() <= 48000:
                raise ValueError("Unsupported speech audio.")
            if rate is not None and rate != w.getframerate():
                raise ValueError("Mixed sample rates.")
            rate = w.getframerate()
            if not 0 < w.getnframes() <= rate * MAX_SECONDS:
                raise ValueError("Speech exceeds duration budget.")
            data = w.readframes(w.getnframes())
        if not data or not any(data):
            raise ValueError("Speech audio is silent.")
        frames = max(48, math.ceil((len(data) / 2 / rate + 0.25) * FPS))
        if frames_total + frames > MAX_SECONDS * FPS:
            raise ValueError("Complete narration exceeds duration budget.")
        # Sample-accurate cumulative frame clock to avoid subtitle drift.
        target_samples = round(Fraction((frames_total + frames) * rate, FPS)) - round(Fraction(frames_total * rate, FPS))
        audio_chunks.append(data + bytes(max(0, target_samples * 2 - len(data))))
        subtitles.append(f"{i+1}\n{_stamp(frames_total)} --> {_stamp(frames_total+frames)}\n{chunk}\n")
        frames_total += frames
        _call([ffmpeg, "-nostdin", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS),
               "-i", str(png), "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "ultrafast",
               "-crf", "25", "-threads", "2", "-pix_fmt", "yuv420p", str(work / f"clip{i:02}.mp4")])
    with wave.open(str(work / "narration.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        for audio in audio_chunks:
            w.writeframes(audio)
    (work / "clips.txt").write_text("".join(f"file 'clip{i:02}.mp4'\n" for i in range(len(chunks))), encoding="ascii")
    video = out / f"{lang}.mp4"
    _call([ffmpeg, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", str(work / "clips.txt"),
           "-i", str(work / "narration.wav"), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "96k", "-threads", "2", "-movflags", "+faststart", str(video)], timeout=120)
    captions = out / f"{lang}.srt"
    captions.write_text("\n".join(subtitles), encoding="utf-8")
    shutil.copyfile(work / "scene00.png", out / f"{lang}.png")
    return {"duration": _verify(ffprobe, video, frames_total / FPS), "scenes": len(chunks),
            "storyboard": chunks, "files": {p.name: {"sha256": sha256(p), "size": p.stat().st_size}
            for p in (video, captions, out / f"{lang}.png")}}


def render_bundle(destination, content, shortfall, *, tools=None, narrate=_narrate):
    """Build both versions in a private unique directory; cleanup on error."""
    content = validate_content(content)
    amount = Decimal(str(shortfall))
    if not amount.is_finite() or not 0 < amount <= Decimal("9999999999.99") or amount != amount.quantize(Decimal(".01")):
        raise ValueError("Invalid verified shortfall.")
    ffmpeg, ffprobe, tts = tools or check_tools()
    destination = Path(destination)
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        results = {}
        with tempfile.TemporaryDirectory(dir=destination) as temporary:
            for lang in LANGS:
                work = Path(temporary) / lang
                work.mkdir()
                results[lang] = render_language(work, destination, lang, content[f"headline_{lang}"], content[f"script_{lang}"],
                                                amount, ffmpeg, ffprobe, tts, narrate)
        return {"renderer": "local-ffmpeg-espeak-v1", "presentation": "publication_candidate_v1", "width": WIDTH, "height": HEIGHT,
                "fps": FPS, "languages": results, "review_required": True, "publication_authorized": False}
    except (Exception, KeyboardInterrupt):
        shutil.rmtree(destination, ignore_errors=True)
        raise
