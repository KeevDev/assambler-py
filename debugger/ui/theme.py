from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap, QPolygonF

BG, PANEL, LINE, GRID = "#0c1017", "#141a24", "#273041", "#19212e"
INK, MUTED = "#e6ebf3", "#94a0b3"
ACCENT, ACCENT_SOFT = "#78a6ff", "#1a2b4a"
HOT, HOT_SOFT = "#fbbf5c", "#3a2a10"
RED = "#f87171"
FIELD = {"op": "#9aa6b6", "rd": "#4ade80", "f3": "#fbbf24", "rs1": "#60a5fa", "rs2": "#b09bfa", "f7": "#f472b6", "imm": "#22d3ee"}

MONO = ["Hack", "JetBrains Mono", "JetBrainsMono NF", "DejaVu Sans Mono", "monospace"]
SANS = ["Inter", "Noto Sans", "DejaVu Sans", "sans-serif"]


def font(size: float, mono: bool = False, bold: bool = False) -> QFont:
    f = QFont()
    f.setFamilies(MONO if mono else SANS)
    f.setPointSizeF(size)
    f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    return f


def color(value: str, alpha: float = 1.0) -> QColor:
    c = QColor(value)
    c.setAlphaF(alpha)
    return c


_SHAPES = {
    "first": [[(3, 3), (5, 3), (5, 15), (3, 15)], [(15, 3), (15, 15), (6, 9)]],
    "prev": [[(13, 3), (13, 15), (4, 9)]],
    "play": [[(5, 2), (5, 16), (15, 9)]],
    "pause": [[(4, 3), (8, 3), (8, 15), (4, 15)], [(10, 3), (14, 3), (14, 15), (10, 15)]],
    "next": [[(5, 3), (5, 15), (14, 9)]],
    "last": [[(13, 3), (15, 3), (15, 15), (13, 15)], [(3, 3), (3, 15), (12, 9)]],
}


def icon(name: str, value: str = INK) -> QIcon:
    result = QIcon()
    for mode, tint in ((QIcon.Mode.Normal, value), (QIcon.Mode.Disabled, "#465063")):
        pixmap = QPixmap(36, 36)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(2, 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(tint))
        for shape in _SHAPES[name]:
            p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in shape]))
        p.end()
        result.addPixmap(pixmap, mode)
    return result


QSS = f"""
* {{ color: {INK}; }}
QMainWindow, QDialog, QMessageBox {{ background: {BG}; }}
QWidget#central {{ background: {BG}; }}
QFrame#panel {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 8px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ color: {MUTED}; }}
QPushButton, QComboBox {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 6px; padding: 7px 12px; }}
QPushButton:hover, QComboBox:hover {{ border-color: {ACCENT}; }}
QPushButton:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #465063; }}
QPushButton:checked {{ background: {ACCENT_SOFT}; border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: {BG}; }}
QPushButton#mode {{ padding: 8px 20px; }}
QPushButton#mode:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: {BG}; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 1px solid {LINE}; selection-background-color: {ACCENT_SOFT}; }}
QPlainTextEdit, QTableWidget {{ background: transparent; border: none; selection-background-color: #2c4470; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 5px 12px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {ACCENT}; border-bottom-color: {ACCENT}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QSplitter::handle {{ background: transparent; }}
QScrollBar {{ background: transparent; border: none; }}
QScrollBar:vertical {{ width: 10px; }}
QScrollBar:horizontal {{ height: 10px; }}
QScrollBar::handle {{ background: {LINE}; border-radius: 5px; min-height: 24px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; width: 0; height: 0; }}
QSlider::groove:horizontal {{ height: 6px; background: {LINE}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {INK}; width: 16px; margin: -5px 0; border-radius: 8px; }}
QToolTip {{ background: {PANEL}; color: {INK}; border: 1px solid {LINE}; padding: 4px; }}
"""
