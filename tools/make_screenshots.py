"""Save the command-line output as PNG screenshots.

    python tools/make_screenshots.py

Runs main.py and run_tests.py, then saves their output in screenshots/.
"""

import os
import re
import subprocess
import sys
import textwrap
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")

BG = (20, 22, 26)
BAR = (38, 41, 47)
FG = (214, 222, 235)
CYAN = (110, 200, 230)
GREEN = (110, 210, 140)
RED = (235, 120, 120)
AMBER = (235, 190, 100)
GREY = (130, 138, 150)
RULE = "=" * 100


def _font(size: int, bold: bool = False):
    if sys.platform == "win32":
        name = "consolab.ttf" if bold else "consola.ttf"
        font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
    else:
        name = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
        font_path = FONT_DIR / name
    return ImageFont.truetype(str(font_path), size)


def _colour(line: str):
    if line.startswith(("CASE ", "POLICY QUESTION ", "RESULT", "LEAVE APPROVAL AGENT", "AI-POWERED")):
        return CYAN
    if line.strip().startswith("DECISION"):
        if "APPROVED" in line:
            return GREEN
        if "REJECTED" in line:
            return RED
        if "PENDING_REVIEW" in line:
            return AMBER
    if "[PASS]" in line:
        return GREEN
    if "[FAIL]" in line:
        return RED
    if line.strip().startswith("status"):
        return AMBER if "NOT_IN_POLICY" in line else GREEN
    if line.startswith(("input:", "----")):
        return GREY
    return FG


def render(text: str, path: Path, caption: str) -> None:
    raw_lines = text.rstrip("\n").split("\n")
    # Wrap long lines to keep the image readable.
    lines = []
    for line in raw_lines:
        if len(line) <= 118:
            lines.append(line)
        else:
            wrapped = textwrap.wrap(line, width=118, subsequent_indent="      ", break_long_words=False)
            lines.extend(wrapped)
    font = _font(15)
    bold = _font(15, bold=True)
    line_height = 21
    char_width = font.getlength("M")
    width = int(max(max(font.getlength(line) for line in lines), 880)) + 56
    height = 44 + line_height * len(lines) + 34

    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)

    # Draw the title bar and its controls.
    draw.rectangle([0, 0, width, 32], fill=BAR)
    for index, colour in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse([14 + index * 20, 11, 24 + index * 20, 21], fill=colour)
    draw.text((width / 2 - 190, 9), "Employee Leave Approval Agent Project By Hardik Mishra", font=_font(13), fill=GREY)

    y = 46
    for line in lines:
        draw.text((28, y), line, font=bold if line.startswith(("CASE", "POLICY QUESTION")) else font, fill=_colour(line))
        y += line_height

    draw.text((28, height - 26), caption, font=_font(12), fill=GREY)
    image.save(path)


def _blocks(output: str):
    """Split output into blocks for each case, question and summary."""
    blocks, current = [], None
    for line in output.split("\n"):
        if line.strip() == RULE or line.startswith("input:"):
            continue
        if line.startswith(("CASE ", "POLICY QUESTION ")):
            if current:
                blocks.append("\n".join(current).strip("\n"))
            current = [line]
        elif line.startswith("RESULT"):
            # Keep both RESULT lines in the summary block.
            if current and current[0].startswith("RESULT"):
                current.append(line)
            else:
                if current:
                    blocks.append("\n".join(current).strip("\n"))
                current = [line]
        elif current is not None:
            current.append(line)
    if current:
        blocks.append("\n".join(current).strip("\n"))
    return [block for block in blocks if block.strip()]


def _slug(block: str) -> str:
    first = block.split("\n", 1)[0]
    match = re.match(r"(CASE \d+/\d+\s+(\w+)|POLICY QUESTION \d+/\d+\s+(\w+))", first)
    if match:
        return (match.group(2) or match.group(3)).lower()
    return re.sub(r"[^a-z0-9]+", "_", first.lower())[:40].strip("_")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()

    stamp = datetime.now().strftime("%d %b %Y, %H:%M IST")
    made = []

    # Save the test summary.
    tests = subprocess.run([sys.executable, "run_tests.py"], cwd=ROOT, capture_output=True, text=True)
    render(
        tests.stdout,
        OUT / "00_test_run.png",
        f"$ python run_tests.py   |   {stamp}   |   exit code {tests.returncode}",
    )
    made.append("00_test_run.png")

    # Save one image for each case and policy question.
    demo = subprocess.run([sys.executable, "main.py"], cwd=ROOT, capture_output=True, text=True)
    for index, block in enumerate(_blocks(demo.stdout), start=1):
        slug = _slug(block)
        name = "99_result.png" if block.startswith("RESULT") else f"{index:02d}_{slug}.png"
        render(block, OUT / name, f"$ python main.py   |   {stamp}")
        made.append(name)

    print(f"wrote {len(made)} screenshots to {OUT}")
    for name in made:
        print(" ", name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
