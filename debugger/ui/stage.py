from PySide6.QtCore import QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme
from .theme import color, font

_KIND = {"ident": ("identificador", theme.ACCENT), "register": ("registro", theme.FIELD["rd"]), "number": ("número", theme.FIELD["imm"]), "reloc": ("relocalización", theme.FIELD["f7"])}
_OPERAND = {"Register": theme.FIELD["rd"], "Immediate": theme.ACCENT, "Memory": theme.FIELD["rs2"]}
_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
_CENTER = Qt.AlignmentFlag.AlignCenter
GAP = 10


def expr_text(e: dict) -> str:
    return f"{e['k']}({', '.join(map(expr_text, e['c']))})" if "c" in e else f"{e['k']}({e['v']})"


class Stage(QWidget):
    def __init__(self):
        super().__init__()
        self.step, self.history, self.t = None, [], 1.0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.animation = QVariantAnimation(self)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(self._advance)

    def _advance(self, value):
        self.t = value
        self.update()

    def show_step(self, step: dict, history: list[dict], duration: int):
        self.step, self.history = step, history
        self.animation.stop()
        self.t = 1.0
        if duration:
            self.animation.setDuration(duration)
            self.animation.start()
        self.update()

    def reveal(self, index: int, count: int) -> float:
        start = 0.7 * index / max(1, count)
        return max(0.0, min(1.0, (self.t - start) / 0.3))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(color(theme.GRID))
        for x in range(0, self.width(), 22):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 22):
            p.drawLine(0, y, self.width(), y)
        if not self.step:
            return
        view = self.step["view"]
        bottom = getattr(self, "draw_" + view["type"])(p, view, 14.0)
        if abs(self.minimumHeight() - int(bottom + 14)) > 1:
            self.setMinimumHeight(int(bottom + 14))

    def text(self, p, x, y, content, size=11, mono=True, value=theme.INK, bold=False) -> float:
        p.setFont(font(size, mono, bold))
        p.setPen(color(value))
        height = p.fontMetrics().height() + 4
        p.drawText(QRectF(x, y, self.width() - x - 14, height), _LEFT, content)
        return y + height

    def calc(self, p, y, lines) -> float:
        for line in lines:
            y = self.text(p, 16, y, line, 11, value=theme.INK)
        return y

    def cards(self, p, y, items) -> float:
        x, row = 16.0, 0.0
        small, big, note = font(9), font(13, True, True), font(9.5, True)
        for i, (label, title, detail, tint) in enumerate(items):
            width = max(QFontMetricsF(small).horizontalAdvance(label), QFontMetricsF(big).horizontalAdvance(title), QFontMetricsF(note).horizontalAdvance(detail)) + 30
            width = max(90.0, min(width, self.width() - 32))
            height = 76.0 if detail else 58.0
            if x + width > self.width() - 14 and x > 16:
                x, y, row = 16.0, y + row + GAP, 0.0
            alpha = self.reveal(i, len(items))
            p.setOpacity(alpha)
            rect = QRectF(x, y + (1 - alpha) * 10, width, height)
            p.setPen(QPen(color(tint, 0.6), 1.2))
            p.setBrush(color(theme.PANEL))
            p.drawRoundedRect(rect, 6, 6)
            for content, f, value, top in ((label, small, tint, 7), (title, big, theme.INK, 25), (detail, note, theme.MUTED, 52)):
                p.setFont(f)
                p.setPen(color(value))
                p.drawText(QRectF(rect.x() + 14, rect.y() + top, width - 20, 24), Qt.AlignmentFlag.AlignLeft, content)
            x, row = x + width + GAP, max(row, height)
        p.setOpacity(1)
        return y + row + GAP

    def draw_tokens(self, p, v, y):
        f = font(14, True)
        metrics = QFontMetricsF(f)
        box = QRectF(16, y, self.width() - 32, 46)
        p.setPen(color(theme.LINE))
        p.setBrush(color(theme.BG))
        p.drawRoundedRect(box, 6, 6)
        p.setFont(f)
        p.save()
        p.setClipRect(box.adjusted(4, 0, -4, 0))
        source = v["source"].expandtabs(8)
        indent = len(source) - len(source.lstrip())
        colors = {}
        for t in v["tokens"]:
            for i in range(t["start"], t["end"]):
                colors[i] = _KIND.get(t["kind"], ("", theme.MUTED))[1]
        x = box.x() + 14
        for i, ch in enumerate(v["source"]):
            if i < indent:
                continue
            p.setPen(color(colors.get(i, "#566175")))
            p.drawText(QRectF(x, box.y(), 40, 46), _LEFT, ch)
            x += metrics.horizontalAdvance(ch)
        p.restore()
        items = []
        for t in v["tokens"]:
            label, tint = _KIND.get(t["kind"], ("signo", theme.MUTED))
            items.append((label, t["text"], "sin valor" if t["value"] is None else f"valor {t['value']}", tint))
        return self.cards(p, y + 60, items)

    def draw_statement(self, p, v, y):
        items = [("etiqueta", name, "", theme.HOT) for name in v["labels"]]
        if v["mnemonic"]:
            items.append(("directiva" if v["mnemonic"].startswith(".") else "instrucción", v["mnemonic"], "", theme.MUTED))
        for o in v["operands"]:
            if o["t"] == "Register":
                detail = f"registro número {o['number']}"
            elif o["t"] == "Memory":
                detail = f"{expr_text(o['expr'])} + {o['base']} (x{o['number']})"
            else:
                detail = expr_text(o["expr"])
            items.append((o["t"], o["text"], detail, _OPERAND[o["t"]]))
        return self.cards(p, y, items)

    def draw_layout(self, p, v, y):
        y = self.text(p, 16, y, f"sección {v['section']}:  {v['before']} + {v['size']} = {v['before'] + v['size']} bytes", 12, value=theme.INK)
        y += 8
        x, f, small = 16.0, font(10.5, True, True), font(9, True)
        for s in self.history:
            if s["phase"] != "pass1" or s["view"]["section"] != v["section"]:
                continue
            w = s["view"]
            labels = [name for name, _ in w["added"]] if w["mnemonic"] not in (".equ", ".set") else []
            if not w["size"] and not labels:
                continue
            new = s is self.step
            title = " ".join([f"{n}:" for n in labels] + ([w["mnemonic"]] if w["size"] else []))
            width = max(QFontMetricsF(f).horizontalAdvance(title), QFontMetricsF(small).horizontalAdvance("0x0000")) + 22
            if x + width > self.width() - 14:
                x, y = 16.0, y + 70
            p.setOpacity(self.t if new else 1)
            p.setPen(QPen(color(theme.HOT if new else theme.LINE), 1.2))
            p.setBrush(color(theme.HOT_SOFT if new else theme.PANEL))
            p.drawRoundedRect(QRectF(x, y, width, 62), 5, 5)
            for content, ff, value, top in ((f"{w['base'] + w['before']:#06x}", small, theme.FIELD["imm"], 5), (title, f, theme.HOT if new else theme.INK, 21), (f"{w['size']} bytes", small, theme.MUTED, 42)):
                p.setFont(ff)
                p.setPen(color(value))
                p.drawText(QRectF(x + 11, y + top, width, 18), _LEFT, content)
            x += width + 6
        p.setOpacity(1)
        return y + 70

    def draw_expand(self, p, v, y):
        y = self.cards(p, y, [("pseudoinstrucción", v["from"], "", theme.HOT)])
        y = self.text(p, 16, y, "↓  se convierte en", 11, mono=False, value=theme.MUTED) + 4
        y = self.cards(p, y, [("instrucción real", t, "", theme.ACCENT) for t in v["to"]])
        return self.calc(p, y + 6, v["calc"])

    def draw_encode(self, p, v, y):
        y = self.text(p, 16, y, v["asm"], 16, bold=True)
        y = self.text(p, 16, y, f"formato {v['fmt']}, dirección {v['addr']:#x}", 10.5, mono=False, value=theme.MUTED) + 10
        cell = (self.width() - 32) / 32
        x, done = 16.0, 0
        for i, f in enumerate(v["fields"]):
            width = cell * f["width"]
            tint = theme.FIELD[f["cls"]]
            p.setOpacity(self.reveal(i, len(v["fields"])))
            p.setPen(QPen(color(tint, 0.65), 1.2))
            p.setBrush(color(tint, 0.13))
            p.drawRect(QRectF(x, y, width, 72))
            p.setFont(font(8.5, True))
            p.setPen(color(theme.MUTED))
            p.drawText(QRectF(x, y + 4, width, 16), _CENTER, f["name"])
            p.setFont(font(min(14, cell * 0.62), True, True))
            p.setPen(color(tint))
            for k, bit in enumerate(f["bits"]):
                p.drawText(QRectF(x + k * cell, y + 22, cell, 24), _CENTER, bit)
            if f["width"] > 1:
                p.setFont(font(8.5, True))
                p.setPen(color(theme.INK))
                p.drawText(QRectF(x - 6, y + 49, width + 12, 18), _CENTER, f["note"])
            x += width
            done += f["width"]
        y += 80
        p.setOpacity(max(0.0, min(1.0, (self.t - 0.6) / 0.4)))
        for i, digit in enumerate(f"{v['word']:08x}"):
            rect = QRectF(16 + i * 4 * cell + 2, y, 4 * cell - 4, 38)
            p.setPen(color(theme.LINE))
            p.setBrush(color(theme.PANEL))
            p.drawRect(rect)
            p.setPen(QPen(color(theme.MUTED), 2))
            p.drawLine(rect.topLeft(), rect.topRight())
            p.setFont(font(16, True, True))
            p.setPen(color(theme.INK))
            p.drawText(rect, _CENTER, digit)
        p.setOpacity(1)
        y = self.text(p, 16, y + 44, "cada 4 bits forman un dígito hexadecimal", 9.5, mono=False, value=theme.MUTED)
        return self.calc(p, y + 8, v["calc"])

    def draw_bytes(self, p, v, y):
        data, unit = v["bytes"][:64], v["unit"]
        x, width = 16.0, 48.0
        named = v["name"] in (".word", ".half", ".byte")
        for i in range(0, len(data), unit):
            part = data[i : i + unit]
            total = width * len(part)
            if x + total > self.width() - 14:
                x, y = 16.0, y + 86
            p.setOpacity(self.reveal(i, len(data)))
            for k, b in enumerate(part):
                rect = QRectF(x + k * width, y, width, 48)
                p.setPen(color(theme.LINE))
                p.setBrush(color(theme.PANEL))
                p.drawRect(rect)
                p.setFont(font(13, True, True))
                p.setPen(color(theme.FIELD["imm"]))
                p.drawText(rect.adjusted(0, 2, 0, -16), _CENTER, f"{b:02x}")
                p.setFont(font(8.5, True))
                p.setPen(color(theme.MUTED))
                p.drawText(rect.adjusted(0, 28, 0, -2), _CENTER, f"{v['addr'] + i + k:04x}")
            if named and i // unit < len(v["operands"]):
                p.setFont(font(11, True))
                p.setPen(color(theme.INK))
                p.drawText(QRectF(x, y + 52, total, 20), _CENTER, v["operands"][i // unit])
            x += total + 14
        p.setOpacity(1)
        y += 86
        if len(v["bytes"]) > 64:
            y = self.text(p, 16, y, f"y {len(v['bytes']) - 64} bytes más", 10, mono=False, value=theme.MUTED)
        return y

    def draw_hex(self, p, v, y):
        for title, content in (("Instrucciones", v["text"]), ("Datos", v["data"])):
            if not content:
                continue
            y = self.text(p, 16, y, title, 10.5, mono=False, value=theme.MUTED) + 2
            words = content.split()
            p.setFont(font(13, True))
            columns = max(1, int((self.width() - 32) // 116))
            for i, w in enumerate(words):
                p.setOpacity(self.reveal(i, len(words)))
                p.setPen(color(theme.FIELD["imm"]))
                p.drawText(QRectF(16 + (i % columns) * 116, y + (i // columns) * 28, 112, 26), _LEFT, w)
            p.setOpacity(1)
            y += ((len(words) - 1) // columns + 1) * 28 + 12
        return y


class Pipeline(QWidget):
    PHASES = [("read", "Lectura", ["lexer", "parser"]), ("pass1", "Pasada 1", ["layout"]), ("pass2", "Pasada 2", ["pseudo", "encoder", "directives"]), ("out", "Salida", ["output"])]

    def __init__(self):
        super().__init__()
        self.step = None
        self.setFixedHeight(62)

    def show_step(self, step):
        self.step = step
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        unit = (self.width() - 3 * 16 - 3 * 6) / 7
        x = 0.0
        for phase, name, modules in self.PHASES:
            active = self.step and self.step["phase"] == phase
            p.setFont(font(9.5, bold=True))
            p.setPen(color(theme.ACCENT if active else theme.MUTED))
            p.drawText(QRectF(x, 0, 200, 18), _LEFT, name)
            for m in modules:
                on = self.step and self.step["module"] == m
                rect = QRectF(x, 22, unit, 36)
                p.setPen(color(theme.ACCENT if on else theme.LINE))
                p.setBrush(color(theme.ACCENT if on else theme.PANEL))
                p.drawRoundedRect(rect, 6, 6)
                p.setFont(font(10.5, True, bool(on)))
                p.setPen(color(theme.BG if on else theme.MUTED))
                p.drawText(rect, _CENTER, m)
                x += unit + 6
            x += 10
