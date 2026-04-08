# ui/theme.py
from PySide6.QtGui import QColor

class Theme:
    def __init__(self):
        # left/right track colors
        self.clip_fill_left  = QColor("#95EAFF")
        self.clip_fill_left_selected = QColor("#00CBFD")

        self.clip_fill_right = QColor("#F897CC")
        self.clip_fill_right_selected = QColor("#FF4FB0")

        # selection highlight
        self.selection_bg = QColor(2, 1, 41)

        # timeline ruler
        self.ruler_bg = QColor("#1E1E1E")
        self.ruler_tick_major = QColor("#FFFFFF")
        self.ruler_tick_minor = QColor("#808080")

        # playhead
        self.playhead_color = QColor("#FFA500")

        # timeline background
        self.background_color = QColor("#111111")

def factor_color_brightness(color: QColor, factor: float = 1.4) -> QColor:
    r = min(int(color.red() * factor), 255)
    g = min(int(color.green() * factor), 255)
    b = min(int(color.blue() * factor), 255)
    return QColor(r, g, b)


def qcolor_to_tuple(c: QColor, alpha: int = 120):
    return (c.red(), c.green(), c.blue(), alpha)
