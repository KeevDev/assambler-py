from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from rv32i import isa
from simulator import ABI, signed

from . import theme
from .theme import color, font

_CENTER = Qt.AlignmentFlag.AlignCenter
STAGES = ["1  Buscar", "2  Decodificar", "3  Ejecutar", "4  Memoria", "5  Escribir"]
BOXES = {
    "pc": (20, 190, 70, 60, "PC"), "imem": (130, 175, 110, 90, "Instrucciones"), "add4": (130, 60, 110, 40, "PC + 4"),
    "reg": (330, 150, 130, 130, "Registros"), "imm": (330, 320, 130, 52, "Inmediato"), "cmp": (560, 60, 110, 52, "Comparador"),
    "dmem": (730, 175, 110, 90, "Datos"), "wb": (880, 190, 60, 60, "Destino"),
}
ALU = [(560, 160), (670, 185), (670, 255), (560, 280), (560, 240), (580, 220), (560, 200)]
WIRES = {
    "pc-imem": [(90, 220), (130, 220)], "pc-add4": [(110, 220), (110, 80), (130, 80)], "imem-reg": [(240, 220), (330, 220)],
    "imem-imm": [(285, 220), (285, 345), (330, 345)], "rs1-alu": [(460, 190), (560, 190)], "rs2-alu": [(460, 245), (560, 245)],
    "imm-alu": [(460, 345), (512, 345), (512, 264), (560, 264)], "pc-alu": [(110, 220), (110, 130), (530, 130), (530, 176), (560, 176)],
    "rs1-cmp": [(460, 190), (492, 190), (492, 74), (560, 74)], "rs2-cmp": [(460, 245), (476, 245), (476, 98), (560, 98)],
    "alu-dmem": [(670, 220), (730, 220)], "rs2-dmem": [(460, 245), (480, 245), (480, 300), (706, 300), (706, 245), (730, 245)],
    "dmem-wb": [(840, 220), (880, 220)], "alu-wb": [(670, 220), (690, 220), (690, 150), (862, 150), (862, 204), (880, 204)],
    "pc4-wb": [(240, 80), (290, 80), (290, 30), (910, 30), (910, 190)], "wb-reg": [(910, 250), (910, 400), (306, 400), (306, 262), (330, 262)],
    "next": [(185, 60), (185, 30), (55, 30), (55, 190)], "jump": [(670, 220), (682, 220), (682, 425), (55, 425), (55, 250)],
}
_WARM = {"jump", "wb-reg"}
_OPS = {"add": "+", "sub": "−", "and": "&", "or": "|", "xor": "^", "sll": "<<", "srl": ">>", "sra": ">>", "slt": "<", "sltu": "<"}
_OPS |= {"addi": "+", "andi": "&", "ori": "|", "xori": "^", "slli": "<<", "srli": ">>", "srai": ">>", "slti": "<", "sltiu": "<"}


def short(value: int) -> str:
    n = signed(value)
    return str(n) if abs(n) < 10000 else f"{value:#x}"


def describe(s: dict) -> dict:
    wires, boxes, labels, texts = {"pc-imem": 0, "pc-add4": 0}, {"pc": 0, "imem": 0, "add4": 0}, [], {"pc": [f"{s['pc']:#x}"], "imem": [f"{s['word']:08x}"]}
    m, fmt = s["m"], s["fmt"]
    branch, load, store, jump = fmt == "B", m in isa.LOADS, m in isa.STORES, m in ("jal", "jalr")
    quiet = m in ("ecall", "ebreak", "fence")

    def put(wire, stage, x=0, y=0, text=None):
        wires[wire] = stage
        if text is not None:
            labels.append((x, y, str(text), wire in _WARM or wire == "rs2-dmem", stage))

    if not quiet:
        put("imem-reg", 1)
        boxes |= {"reg": 1, "alu": 2}
        reads_a, reads_b = fmt in "RISB", fmt in "RSB"
        first = f"{ABI[s['rs1']]} = {short(s['a'])}" if reads_a else ""
        texts["reg"] = [first] + (["", f"{ABI[s['rs2']]} = {short(s['b'])}"] if reads_b else [])
        if fmt != "R":
            value = f"{s['imm']:#x}" if fmt == "U" else str(s["imm"])
            put("imem-imm", 1)
            put("imm-alu", 2, 512, 305, value)
            boxes["imm"] = 1
            texts["imm"] = [value]
        if reads_a and not branch:
            put("rs1-alu", 2, 508, 180, short(s["a"]))
        if fmt == "R":
            put("rs2-alu", 2, 508, 235, short(s["b"]))
        if branch or m in ("jal", "auipc"):
            put("pc-alu", 2, 330, 121, f"PC = {s['pc']:#x}")
        texts["alu"] = ["pasa" if m == "lui" else _OPS.get(m, "+")]
        if branch:
            put("rs1-cmp", 2)
            put("rs2-cmp", 2)
            boxes["cmp"] = 2
            texts["cmp"] = ["sí salta" if s["taken"] else "no salta"]
        if load or store:
            put("alu-dmem", 3, 701, 210, f"{s['alu']:#x}")
            boxes["dmem"] = 3
            texts["dmem"] = ["lee" if load else "guarda", short(s["mem"]["value"])]
        if store:
            put("rs2-dmem", 3, 600, 291, short(s["b"]))
        if load:
            put("dmem-wb", 4, 860, 238, short(s["result"]))
        elif jump and s["rd"]:
            put("pc4-wb", 4, 600, 21, f"{s['pc'] + 4:#x}")
        elif s["result"] is not None and not jump:
            put("alu-wb", 4, 775, 140, short(s["result"]))
        if s["reg"]:
            put("wb-reg", 4, 620, 391, f"{ABI[s['rd']]} ← {short(s['result'])}")
            boxes["wb"] = 4
            texts["wb"] = [ABI[s["rd"]]]
    if s["next"] == s["pc"] + 4:
        put("next", 4, 120, 20, f"{s['next']:#x}")
    else:
        put("jump", 4, 330, 416, f"salta a {s['next']:#x}")
    return {"wires": wires, "boxes": boxes, "labels": labels, "texts": texts}


class Datapath(QWidget):
    WIDTH, HEIGHT = 960, 490

    def __init__(self):
        super().__init__()
        self.info, self.pc, self.progress, self.speed, self.dash = None, 0, 5.0, 0.0, 0.0
        self.setMinimumSize(520, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)

    def show_step(self, step, pc: int, duration: int):
        self.info = describe(step) if step else None
        self.pc = pc
        self.progress = 0.0 if duration and step else 5.0
        self.speed = 5.0 * 33 / duration if duration else 0.0
        self.timer.start() if step and self.isVisible() else self.timer.stop()
        self.update()

    def showEvent(self, event):
        if self.info:
            self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()

    def _tick(self):
        self.progress = min(5.0, self.progress + self.speed)
        self.dash = (self.dash - 0.35) % 13
        self.update()

    def reached(self, stage: int) -> bool:
        return self.progress >= stage

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(color(theme.GRID))
        for x in range(0, self.width(), 22):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 22):
            p.drawLine(0, y, self.width(), y)
        scale = min(self.width() / self.WIDTH, self.height() / self.HEIGHT)
        p.translate((self.width() - self.WIDTH * scale) / 2, (self.height() - self.HEIGHT * scale) / 2)
        p.scale(scale, scale)

        info = self.info or {"wires": {}, "boxes": {}, "labels": [], "texts": {"pc": [f"{self.pc:#x}"]}}
        for i, name in enumerate(STAGES):
            on = bool(self.info) and self.reached(i) and i in info["wires"].values()
            now = on and self.progress < min(i + 1, 5)
            rect = QRectF(20 + i * 186, 4, 176, 26)
            p.setPen(color(theme.ACCENT if on else theme.LINE))
            p.setBrush(color(theme.ACCENT if now else theme.ACCENT_SOFT if on else theme.PANEL))
            p.drawRoundedRect(rect, 5, 5)
            p.setFont(font(9.5, bold=True))
            p.setPen(color(theme.BG if now else theme.ACCENT if on else theme.MUTED))
            p.drawText(rect, _CENTER, name)
        p.translate(0, 38)

        for wire, points in WIRES.items():
            if wire not in info["wires"] or not self.reached(info["wires"][wire]):
                self._wire(p, points, QPen(color(theme.LINE), 2))
        for wire, stage in info["wires"].items():
            if not self.reached(stage):
                continue
            pen = QPen(color(theme.HOT if wire in _WARM else theme.ACCENT), 3)
            pen.setDashPattern([2.7, 1.7])
            pen.setDashOffset(self.dash)
            self._wire(p, WIRES[wire], pen)
        for name, (x, y, w, h, title) in BOXES.items():
            self._box(p, info, name, QRectF(x, y, w, h), title)
        on = "alu" in info["boxes"] and self.reached(info["boxes"]["alu"])
        p.setPen(QPen(color(theme.ACCENT if on else theme.LINE), 2.5 if on else 1.5))
        p.setBrush(color(theme.ACCENT_SOFT if on else theme.PANEL))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ALU]))
        self._lines(p, QRectF(582, 192, 84, 60), "ALU", info["texts"].get("alu", []) if on else [])

        for wire, stage in info["wires"].items():
            if stage <= self.progress < stage + 1:
                self._packet(p, wire, self.progress - stage)
        for x, y, text, warm, stage in info["labels"]:
            if self.progress >= min(stage + 0.5, 5):
                path = QPainterPath()
                f = font(9.5, True, True)
                path.addText(QPointF(0, 0), f, text)
                path.translate(x - path.boundingRect().width() / 2, y)
                p.strokePath(path, QPen(color(theme.BG), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.fillPath(path, color(theme.HOT if warm else theme.ACCENT))

    def _wire(self, p, points, pen):
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))

    def _packet(self, p, wire, t):
        lines = [QLineF(*a, *b) for a, b in zip(WIRES[wire], WIRES[wire][1:])]
        left = t * sum(line.length() for line in lines)
        for line in lines:
            if left <= line.length():
                p.setPen(QPen(color(theme.BG), 2))
                p.setBrush(color(theme.HOT))
                p.drawEllipse(line.pointAt(left / line.length()), 7, 7)
                return
            left -= line.length()

    def _box(self, p, info, name, rect, title):
        on = name in info["boxes"] and self.reached(info["boxes"][name])
        p.setPen(QPen(color(theme.ACCENT if on else theme.LINE), 2.5 if on else 1.5))
        p.setBrush(color(theme.ACCENT_SOFT if on else theme.PANEL))
        p.drawRoundedRect(rect, 6, 6)
        self._lines(p, rect, title, info["texts"].get(name, []) if on or not self.info else [])

    def _lines(self, p, rect, title, lines):
        p.setFont(font(8.5))
        p.setPen(color(theme.MUTED))
        p.drawText(QRectF(rect.x(), rect.y() + 4, rect.width(), 18), _CENTER, title)
        p.setFont(font(10, True, True))
        p.setPen(color(theme.INK))
        for k, line in enumerate(lines):
            p.drawText(QRectF(rect.x(), rect.y() + 24 + 22 * k, rect.width(), 20), _CENTER, line)
