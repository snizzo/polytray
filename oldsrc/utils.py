"""Shared helpers used across the app."""

from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap

# Tray icon file (optional): put a square PNG here, e.g. 64x64 with
# transparent background. Falls back to a themed icon, then a drawn square.
# Lives next to main.py, one level above this src/ package dir.
ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "icon.png"

# Target hues (Qt HSV, 0-359) for the generated status variants.
_RED_HUE = 0    # engine stopped
_ORANGE_HUE = 25  # engine loading

# Cache of generated variants, keyed by target hue.
_variants: dict[int, QIcon] = {}


class Utility:
    """Small collection of static helpers."""

    @staticmethod
    def make_icon() -> QIcon:
        """Resolve the tray icon: assets/icon.png -> theme icon -> drawn."""
        if ICON_PATH.exists():
            icon = QIcon(str(ICON_PATH))
            if not icon.isNull():
                return icon

        icon = QIcon.fromTheme("utilities-system-monitor")
        if not icon.isNull():
            return icon

        # Fallback: draw a simple colored square
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setBrush(QColor("#4a86e8"))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRect(4, 4, 56, 56), 12, 12)
        painter.end()
        return QIcon(pixmap)

    @staticmethod
    def make_stopped_icon() -> QIcon:
        """Red variant of the tray icon (engine stopped)."""
        return Utility._variant(_RED_HUE)

    @staticmethod
    def make_loading_icon() -> QIcon:
        """Orange variant of the tray icon (engine loading)."""
        return Utility._variant(_ORANGE_HUE)

    @staticmethod
    def _variant(hue: int) -> QIcon:
        """Generate a hue-shifted variant of the base icon, cached.

        Remaps green-ish hues to the target hue while keeping saturation,
        brightness, and transparency, so the shape/shading of the original
        is preserved.
        """
        if hue in _variants:
            return _variants[hue]

        pixmap = Utility.make_icon().pixmap(64, 64)
        image = pixmap.toImage().convertToFormat(QImage.Format_ARGB32)

        for y in range(image.height()):
            for x in range(image.width()):
                px = image.pixel(x, y)
                alpha = (px >> 24) & 0xFF
                color = QColor((px >> 16) & 0xFF, (px >> 8) & 0xFF, px & 0xFF)
                color.setAlpha(alpha)
                h, s, v, _ = color.getHsv()
                # green-ish -> target hue, keep everything else untouched
                if alpha > 0 and s > 40 and 25 <= h <= 175:
                    color.setHsv(hue, s, v)
                image.setPixel(x, y, color.rgba())

        icon = QIcon(QPixmap.fromImage(image))
        _variants[hue] = icon
        return icon