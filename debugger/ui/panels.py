from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QTextCursor, QTextFormat
from PySide6.QtWidgets import QAbstractItemView, QFrame, QHeaderView, QLabel, QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit, QVBoxLayout, QWidget

from simulator import ABI, signed
from trace import SOURCES

from . import theme
from .theme import color, font


class Panel(QFrame):
    def __init__(self, title: str, *widgets):
        super().__init__()
        self.setObjectName("panel")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(12, 10, 12, 10)
        self.box.setSpacing(8)
        self.setMinimumWidth(240)
        self.title = QLabel(title)
        self.title.setObjectName("title")
        self.title.setFont(font(9.5, bold=True))
        self.box.addWidget(self.title)
        for w in widgets:
            self.box.addWidget(w)


class Rows(QTableWidget):
    def __init__(self):
        super().__init__(0, 2)
        self.setFont(font(10.5, True))
        self.horizontalHeader().hide()
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(25)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.setShowGrid(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def fill(self, rows: list[tuple[str, str, str]], empty: str):
        self.setRowCount(len(rows) or 1)
        if not rows:
            rows = [(empty, "", "")]
        for r, (name, value, state) in enumerate(rows):
            for c, content in enumerate((name, value)):
                item = QTableWidgetItem(content)
                item.setForeground(QColor(theme.HOT if state == "new" else theme.MUTED if c == 0 else theme.INK))
                if state:
                    item.setBackground(QColor(theme.HOT_SOFT if state == "new" else theme.ACCENT_SOFT))
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(r, c, item)
            if state:
                self.scrollToItem(self.item(r, 0))


class Registers(QWidget):
    ROW = 23

    def __init__(self):
        super().__init__()
        self.values, self.read, self.written, self.hexadecimal = [0] * 32, set(), None, False
        self.setFixedHeight(16 * self.ROW)
        self.setMouseTracking(True)

    def show_state(self, values, read, written):
        self.values, self.read, self.written = values, read, written
        self.update()

    def set_hexadecimal(self, on: bool):
        self.hexadecimal = on
        self.update()

    def mouseMoveEvent(self, event):
        n = int(event.position().y() // self.ROW) + (16 if event.position().x() > self.width() / 2 else 0)
        if 0 <= n < 32:
            v = self.values[n]
            self.setToolTip(f"x{n} ({ABI[n]})\n{signed(v)}\n{v:#010x}")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        half = self.width() / 2
        for n in range(32):
            rect = QRectF(half * (n // 16) + 2, (n % 16) * self.ROW + 1, half - 4, self.ROW - 2)
            new, read = n == self.written, n in self.read
            if new or read:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color(theme.HOT_SOFT if new else theme.ACCENT_SOFT))
                p.drawRoundedRect(rect, 4, 4)
            v = self.values[n]
            p.setFont(font(10, True, new))
            p.setPen(color(theme.MUTED))
            p.drawText(rect.adjusted(7, 0, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, ABI[n])
            p.setPen(color(theme.HOT if new else theme.INK if v else "#5a6577"))
            p.drawText(rect.adjusted(0, 0, -7, 0), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{v:x}" if self.hexadecimal else str(signed(v)))


class PythonCode(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setFont(font(9.5, True))

    def show_refs(self, refs: list[dict]):
        while self.count():
            page = self.widget(0)
            self.removeTab(0)
            page.deleteLater()
        for ref in refs:
            view = QPlainTextEdit()
            view.setReadOnly(True)
            view.setFont(font(10, True))
            view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            view.setFrameShape(QFrame.Shape.NoFrame)
            lines = range(ref["start"], ref["end"] + 1)
            view.setPlainText("\n".join(f"{n:4}  {SOURCES[ref['file']][n - 1]}" for n in lines))
            cursor = QTextCursor(view.document())
            cursor.select(QTextCursor.SelectionType.Document)
            f = cursor.charFormat()
            f.setForeground(QColor("#6f7b8f"))
            cursor.setCharFormat(f)
            selections = []
            for n in ref["hits"]:
                s = QTextEdit.ExtraSelection()
                s.format.setBackground(QColor(theme.ACCENT_SOFT))
                s.format.setForeground(QColor(theme.INK))
                s.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                s.cursor = QTextCursor(view.document().findBlockByNumber(n - ref["start"]))
                s.cursor.select(QTextCursor.SelectionType.LineUnderCursor)
                selections.append(s)
            view.setExtraSelections(selections)
            name = "fila de la tabla" if ref["fn"] == "<lambda>" else ref["fn"] + "()"
            self.addTab(view, f"{ref['file']}  {name}")
            last = ref["hits"][-1] - ref["start"]
            view.verticalScrollBar().setValue(max(0, last - 5))
