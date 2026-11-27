import re

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from rv32i import encoder, isa, pseudo

from . import theme

_REGISTERS = "|".join(sorted(isa.REGISTERS, key=len, reverse=True))
_MNEMONICS = "|".join(sorted(map(re.escape, encoder.BASE | pseudo.PSEUDO), key=len, reverse=True))
_RULES = [
    (re.compile(rf"(?<![\w.])(?:{_MNEMONICS})(?![\w.])", re.I), theme.ACCENT),
    (re.compile(rf"(?<![\w.])(?:{_REGISTERS})(?![\w.])", re.I), theme.FIELD["rd"]),
    (re.compile(r"(?<![\w.])-?(?:0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)\b"), theme.FIELD["imm"]),
    (re.compile(r"(?<![\w.])\.\w+|%(?:hi|lo)\b"), theme.FIELD["f7"]),
    (re.compile(r"[\w.$]+(?=\s*:)"), theme.HOT),
    (re.compile(r"(?:#|//|;).*"), "#6b778b"),
]


class Highlighter(QSyntaxHighlighter):
    def highlightBlock(self, text):
        for pattern, value in _RULES:
            f = QTextCharFormat()
            f.setForeground(QColor(value))
            for m in pattern.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), f)


class Gutter(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setToolTip("Clic: poner o quitar un punto de parada")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(self.editor.gutter_width, 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)

    def mousePressEvent(self, event):
        block = self.editor.cursorForPosition(QPoint(0, int(event.position().y()))).block()
        self.editor.gutter_clicked.emit(block.blockNumber() + 1)


class CodeEditor(QPlainTextEdit):
    gutter_clicked = Signal(int)
    gutter_width = 96

    def __init__(self):
        super().__init__()
        self.setFont(theme.font(11, mono=True))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 8)
        self.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.highlighter = Highlighter(self.document())
        self.gutter = Gutter(self)
        self.setViewportMargins(self.gutter_width, 0, 0, 0)
        self.updateRequest.connect(self._scroll_gutter)
        self.current = self.next = None
        self.error_lines: set[int] = set()
        self.breakpoints: set[int] = set()
        self.addresses: dict[int, int] = {}

    def resizeEvent(self, event):
        super().resizeEvent(event)
        r = self.contentsRect()
        self.gutter.setGeometry(QRect(r.left(), r.top(), self.gutter_width, r.height()))

    def _scroll_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())

    def set_marks(self, current=None, upcoming=None, addresses=None, breakpoints=(), error_lines=()):
        self.current, self.next = current, upcoming
        self.addresses = addresses or {}
        self.breakpoints, self.error_lines = set(breakpoints), set(error_lines)
        selections = []
        for line, background in [(upcoming, theme.HOT_SOFT), (current, theme.ACCENT_SOFT), *((n, "#3b1c22") for n in self.error_lines)]:
            block = self.document().findBlockByNumber((line or 0) - 1)
            if not block.isValid():
                continue
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor(background))
            s.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            s.cursor = QTextCursor(block)
            selections.append(s)
        self.setExtraSelections(selections)
        self.gutter.update()
        self.reveal(current or upcoming)

    def reveal(self, line):
        block = self.document().findBlockByNumber((line or 0) - 1)
        if not block.isValid():
            return
        top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        if top < 0 or top > self.viewport().height() - 30:
            bar = self.verticalScrollBar()
            bar.setValue(max(0, line - bar.pageStep() // 2))

    def paint_gutter(self, event):
        p = QPainter(self.gutter)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(theme.font(9.5, mono=True))
        block = self.firstVisibleBlock()
        geometry = self.blockBoundingGeometry(block).translated(self.contentOffset())
        top, height = geometry.top(), self.blockBoundingRect(block).height()
        while block.isValid() and top <= event.rect().bottom():
            n = block.blockNumber() + 1
            middle = top + height / 2
            if n in self.breakpoints:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.RED))
                p.drawEllipse(QPointF(9, middle), 5, 5)
            if n in (self.next, self.current):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.HOT if n == self.next else theme.ACCENT))
                p.drawPolygon(QPolygonF([QPointF(17, middle - 5), QPointF(17, middle + 5), QPointF(25, middle)]))
            p.setPen(QColor(theme.RED if n in self.error_lines else theme.MUTED))
            p.drawText(QRect(24, int(top), 24, int(height)), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(n))
            if n in self.addresses:
                p.setPen(QColor(theme.FIELD["imm"]))
                p.drawText(QRect(52, int(top), 38, int(height)), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{self.addresses[n]:04x}")
            top += height
            block = block.next()
