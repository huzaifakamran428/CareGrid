#!/usr/bin/env python3
"""Apply the existing CareGrid logo and display name to the local iOS Runner.

Run on macOS after generating ios/ (if necessary). No dependencies beyond
Python 3 and the macOS sips utility. Does not touch signing or bundle IDs.
"""
import argparse
import json
import plistlib
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOGO = ROOT / "assets/icons/caregrid_launcher.jpg"
RUNNER = ROOT / "ios/Runner"
CATALOG = RUNNER / "Assets.xcassets/AppIcon.appiconset"
CONTENTS = CATALOG / "Contents.json"
INFO = RUNNER / "Info.plist"


def sips(*args):
    return subprocess.check_output(["sips", *map(str, args)], text=True)


def image_properties(path):
    output = sips("-g", "pixelWidth", "-g", "pixelHeight",
                  "-g", "hasAlpha", path)
    return dict(line.strip().split(": ", 1) for line in output.splitlines()
                if ": " in line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logo", type=Path, default=DEFAULT_LOGO,
                        help="Optional original square, opaque CareGrid logo (JPEG or PNG).")
    args = parser.parse_args()
    if not INFO.is_file() or not CONTENTS.is_file():
        parser.error("iOS Runner not found. From mobile_app run "
                     "flutter create --platforms=ios . only if iOS is missing.")
    if not args.logo.is_file():
        parser.error(f"Logo not found: {args.logo}")
    if not shutil.which("sips"):
        parser.error("Run this script on macOS.")
    props = image_properties(args.logo)
    if props.get("hasAlpha") != "no":
        parser.error("Choose an opaque logo; iOS launcher icons must not have transparency.")
    if props.get("pixelWidth") != props.get("pixelHeight"):
        parser.error("Use a square CareGrid logo so the mark is not stretched.")

    catalog = json.loads(CONTENTS.read_text(encoding="utf-8"))
    info = plistlib.loads(INFO.read_bytes())
    info["CFBundleDisplayName"] = "CareGrid"
    info["CFBundleName"] = "CareGrid"
    generated = {}
    with tempfile.TemporaryDirectory(prefix="caregrid-icons-") as temp:
        temp_dir = Path(temp)
        for index, slot in enumerate(catalog["images"]):
            # Leave unassigned optional dark/tinted appearances to iOS.
            if slot.get("appearances") and not slot.get("filename"):
                continue
            size = slot.get("size", "1024x1024").split("x")
            scale = float(slot.get("scale", "1x").rstrip("x"))
            width, height = (round(float(d) * scale) for d in size)
            if width != height or width <= 0:
                raise ValueError(f"Invalid iOS icon slot: {slot}")
            filename = slot.get("filename") or f"CareGrid-{index}-{width}.png"
            if Path(filename).name != filename or not filename.lower().endswith(".png"):
                raise ValueError(f"Unexpected app icon filename: {filename}")
            if filename in generated:
                if generated[filename] != width:
                    raise ValueError(f"Conflicting icon sizes: {filename}")
            else:
                out = temp_dir / filename
                sips("-s", "format", "png", "-z", height, width,
                     args.logo, "--out", out)
                result = image_properties(out)
                if (result.get("pixelWidth") != str(width) or
                        result.get("pixelHeight") != str(height) or
                        result.get("hasAlpha") != "no"):
                    raise ValueError(f"Generated icon did not pass validation: {filename}")
                generated[filename] = width
            slot["filename"] = filename
        if not generated:
            raise ValueError("No iOS icon slots were generated.")

        # Write only after all generated icons pass size/opacity validation.
        for filename in generated:
            shutil.copyfile(temp_dir / filename, CATALOG / filename)
        CONTENTS.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        INFO.write_bytes(plistlib.dumps(info, sort_keys=False))

    print(f"CareGrid branding applied: {len(generated)} iOS icon files.")
    print("Home-screen display name: CareGrid")
    print("Existing signing settings and bundle identifier were not changed.")


if __name__ == "__main__":
    main()
