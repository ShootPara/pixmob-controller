"""Select a local plot font with a Pillow-supplied fallback."""
import os
from pathlib import Path

from PIL import ImageFont


def font(size, bold=False):
    windir = os.environ.get("WINDIR")
    if windir:
        name = "segoeuib.ttf" if bold else "segoeui.ttf"
        path = Path(windir) / "Fonts" / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)
