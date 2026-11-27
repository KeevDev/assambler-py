import re
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea,
    QSlider, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from session import Session

from . import theme
from .datapath import Datapath
from .editor import CodeEditor
from .panels import Panel, PythonCode, Registers, Rows
from .stage import Pipeline, Stage
from .theme import font

SPEEDS = {"Lento": 2600, "Normal": 1500, "Rápido": 600, "Muy rápido": 150}
REASONS = {"loop": "El programa llegó a su bucle final.", "ecall": "El programa terminó con ecall.", "ebreak": "El programa terminó con ebreak."}


def rich(text: str) -> str:
    text = re.sub(r"`([^`]+)`", rf'<span style="font-family:Hack,monospace;color:{theme.ACCENT}">\1</span>', escape(text))
    return re.sub(r"\*\*(.+?)\*\*", rf'<b style="color:{theme.HOT}">\1</b>', text)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.session = Session()
        self.path: Path | None = None
        self.stale = False
        self.setWindowTitle("Depurador RV32I")
        self.resize(1560, 920)
        self._build()
        self._actions()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._play_tick)

    def _button(self, text="", tip="", icon=None, name=None, slot=None, checkable=False):
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setCheckable(checkable)
        if icon:
            b.setIcon(theme.icon(icon, theme.BG if name == "primary" else theme.INK))
        if name:
            b.setObjectName(name)
        if slot:
            b.clicked.connect(slot)
        return b

    def _build(self):
        self.editor = CodeEditor()
        self.editor.gutter_clicked.connect(self.toggle_breakpoint)
        self.editor.textChanged.connect(self._edited)
        self.errors = QLabel()
        self.errors.setWordWrap(True)
        self.errors.setStyleSheet(f"color: {theme.RED}")
        self.errors.hide()
        left = self.program = Panel("Programa", self.editor, self.errors)

        self.heading, self.sentence, self.run_heading, self.run_sentence = QLabel(), QLabel(), QLabel(), QLabel()
        for h, s in ((self.heading, self.sentence), (self.run_heading, self.run_sentence)):
            h.setFont(font(15, bold=True))
            s.setFont(font(11.5))
            s.setWordWrap(True)
            s.setMinimumHeight(44)
            s.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.run_heading.setTextFormat(Qt.TextFormat.RichText)
        self.pipeline, self.stage, self.python = Pipeline(), Stage(), PythonCode()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.stage)
        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(Panel("Qué está pasando", self.heading, self.sentence, scroll))
        split.addWidget(Panel("Código de Python que se ejecutó en este paso", self.python))
        split.setSizes([470, 300])
        asm_page = QWidget()
        box = QVBoxLayout(asm_page)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.pipeline)
        box.addWidget(split, 1)

        self.datapath = Datapath()
        run_panel = Panel("Qué está pasando", self.run_heading, self.run_sentence, self.datapath)
        run_panel.box.setStretch(3, 1)
        self.center = QStackedWidget()
        self.center.addWidget(asm_page)
        self.center.addWidget(run_panel)

        self.symbols, self.generated, self.memory, self.registers = Rows(), Rows(), Rows(), Registers()
        self.right = QStackedWidget()
        self.right.addWidget(self._column(Panel("Tabla de símbolos", self.symbols), Panel("Memoria generada", self.generated)))
        base = self._button("Hexadecimal", "Muestra los valores en hexadecimal", checkable=True)
        base.toggled.connect(lambda on: (self.registers.set_hexadecimal(on), self.refresh(0)))
        self.right.addWidget(self._column(Panel("Registros (azul: leído, amarillo: cambió)", self.registers, base), Panel("Memoria de datos", self.memory)))

        body = QSplitter()
        for w in (left, self.center, self.right):
            body.addWidget(w)
        body.setSizes([400, 840, 320])
        body.setChildrenCollapsible(False)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.mode_buttons = {"asm": self._button("Ensamblar", "Cómo el ensamblador traduce el programa", name="mode", checkable=True), "run": self._button("Ejecutar", "Cómo el procesador ejecuta el programa", name="mode", checkable=True)}
        group = QButtonGroup(self)
        for mode, b in self.mode_buttons.items():
            group.addButton(b)
            b.clicked.connect(lambda _, m=mode: self.set_mode(m))
        self.status = QLabel()
        self.status.setObjectName("title")
        for b in self.mode_buttons.values():
            top.addWidget(b)
        top.addSpacing(12)
        top.addWidget(self.status, 1)
        top.addWidget(self._button("Guardar", "Ctrl+S", slot=self.save))
        self.assemble_button = self._button("Volver a ensamblar", "Ctrl+Enter", slot=lambda: self.assemble())
        top.addWidget(self.assemble_button)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.first = self._button(tip="Ir al inicio", icon="first", slot=lambda: self.user_go(0))
        self.prev = self._button(tip="Paso atrás (Shift+F10)", icon="prev", slot=lambda: self.user_move(-1))
        self.play = self._button(tip="Reproducir o pausar (F6)", icon="play", name="primary", slot=self.toggle_play)
        self.next = self._button(tip="Paso adelante (F10)", icon="next", slot=lambda: self.user_move(1))
        self.last = self._button(tip="Ir al final", icon="last", slot=lambda: self.user_go(self.session.total))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.valueChanged.connect(self._slid)
        self.counter = QLabel()
        self.counter.setFont(font(11, True))
        self.counter.setMinimumWidth(150)
        self.speed = QComboBox()
        self.speed.addItems(SPEEDS)
        self.speed.setCurrentText("Normal")
        self.speed.currentTextChanged.connect(lambda t: self.timer.setInterval(SPEEDS[t]))
        back = self._button("Parada anterior", "Retrocede hasta el punto de parada anterior (Shift+F5)", slot=lambda: self.user_go(self.session.previous_stop() if self.session.trace else 0))
        forward = self._button("Parada siguiente", "Avanza hasta el próximo punto de parada (F5)", slot=lambda: self.user_go(self.session.next_stop() if self.session.trace else 0))
        for w in (self.first, self.prev, self.play, self.next, self.last, back, forward):
            bar.addWidget(w)
        bar.addWidget(self.slider, 1)
        bar.addWidget(self.counter)
        bar.addWidget(self.speed)

        central = QWidget()
        central.setObjectName("central")
        box = QVBoxLayout(central)
        box.setContentsMargins(12, 10, 12, 12)
        box.setSpacing(10)
        box.addLayout(top)
        box.addWidget(body, 1)
        box.addLayout(bar)
        self.setCentralWidget(central)
        self.slider.setFocus()

    def _column(self, *panels):
        w = QSplitter(Qt.Orientation.Vertical)
        for p in panels:
            p.box.setAlignment(p.title, Qt.AlignmentFlag.AlignTop)
            w.addWidget(p)
        return w

    def _actions(self):
        for keys, slot in {
            "F10": lambda: self.user_move(1), "Shift+F10": lambda: self.user_move(-1), "F6": self.toggle_play,
            "F5": lambda: self.user_go(self.session.next_stop() if self.session.trace else 0),
            "Shift+F5": lambda: self.user_go(self.session.previous_stop() if self.session.trace else 0),
            "F9": lambda: self.toggle_breakpoint(self.editor.textCursor().blockNumber() + 1),
            "Ctrl+Return": lambda: self.assemble(), "Ctrl+S": self.save,
        }.items():
            action = QAction(self)
            action.setShortcut(QKeySequence(keys))
            action.triggered.connect(lambda _=False, s=slot: s())
            self.addAction(action)

    def load(self, path: Path):
        self.path = path
        self.session.breakpoints.clear()
        self.editor.setPlainText(path.read_text())
        self.editor.document().setModified(False)
        self.assemble()
        self._title()

    def _title(self):
        mark = "*" if self.editor.document().isModified() else ""
        name = self.path.name if self.path else ""
        self.program.title.setText(f"{mark}{name}")
        self.program.title.setToolTip(str(self.path))
        self.setWindowTitle(f"{mark}{name}  ·  Depurador RV32I")

    def _confirm_discard(self) -> bool:
        if not self.editor.document().isModified():
            return True
        answer = QMessageBox.question(self, "Cambios sin guardar", "El programa tiene cambios sin guardar. ¿Descartarlos?")
        return answer == QMessageBox.StandardButton.Yes

    def save(self):
        self.path.write_text(self.editor.toPlainText())
        self.editor.document().setModified(False)
        self._title()

    def closeEvent(self, event):
        event.accept() if self._confirm_discard() else event.ignore()

    def _edited(self):
        if self.editor.toPlainText() != self.session.source:
            self.stale = True
            self.stop()
            self.next.setEnabled(True)
            self.editor.set_marks(breakpoints=self.session.breakpoints)
            self.status.setText("El código cambió. Al avanzar se vuelve a ensamblar.")
        self._title()

    def assemble(self) -> bool:
        self.stop()
        ok = self.session.load(self.editor.toPlainText())
        self.stale = False
        self.errors.setText("\n".join(f"línea {e['line']}: {e['text']}" for e in self.session.errors))
        self.errors.setVisible(not ok)
        self.status.setText("" if ok else "El programa tiene errores.")
        self.refresh(0)
        return ok

    def ready(self) -> bool:
        if self.stale:
            self.assemble()
            return False
        return self.session.trace is not None

    def toggle_breakpoint(self, line):
        self.session.toggle_breakpoint(line)
        self.refresh(0)

    def set_mode(self, mode):
        self.stop()
        self.session.mode = mode
        if self.stale:
            self.assemble()
        self.refresh(0)

    def user_go(self, position):
        self.stop()
        if self.ready():
            self._go(position)

    def user_move(self, delta):
        self.user_go(self.session.position + delta)

    def _go(self, position):
        forward = position == self.session.position + 1
        if self.session.go(position):
            self.refresh(int(min(SPEEDS[self.speed.currentText()] * 0.85, 1800)) if forward else 0)

    def _slid(self, value):
        if value != self.session.position and self.session.trace:
            self.stop()
            self._go(value)

    def toggle_play(self):
        if self.timer.isActive():
            return self.stop()
        if not self.ready():
            return
        if self.session.position == self.session.total:
            self._go(0)
        self.play.setIcon(theme.icon("pause", theme.BG))
        self.timer.start(SPEEDS[self.speed.currentText()])

    def stop(self):
        if hasattr(self, "timer"):
            self.timer.stop()
        self.play.setIcon(theme.icon("play", theme.BG))

    def _play_tick(self):
        self._go(self.session.position + 1)
        if self.session.position == self.session.total or self.session.position in self.session.stops():
            self.stop()

    def refresh(self, duration: int):
        s = self.session
        for mode, b in self.mode_buttons.items():
            b.setChecked(mode == s.mode)
        index = 0 if s.mode == "asm" else 1
        self.center.setCurrentIndex(index)
        self.right.setCurrentIndex(index)
        ok = s.trace is not None
        for b in (self.first, self.prev):
            b.setEnabled(ok and s.position > 0)
        for b in (self.next, self.last):
            b.setEnabled(ok and s.position < s.total)
        self.slider.blockSignals(True)
        self.slider.setRange(0, s.total)
        self.slider.setValue(s.position)
        self.slider.blockSignals(False)
        self.slider.setEnabled(ok)
        if not ok:
            self.counter.setText("")
            self.editor.set_marks(breakpoints=s.breakpoints, error_lines=[e["line"] for e in s.errors])
            self._refresh_empty()
            return
        self.counter.setText(f"Paso {s.position + 1} de {s.total + 1}" if s.mode == "asm" else f"Paso {s.position} de {s.total}")
        self._refresh_asm(duration) if s.mode == "asm" else self._refresh_run(duration)

    def _refresh_empty(self):
        for heading, sentence in ((self.heading, self.sentence), (self.run_heading, self.run_sentence)):
            heading.setText("El programa tiene errores")
            sentence.setText("Corrige las líneas marcadas en rojo y vuelve a ensamblar (Ctrl+Enter).")
        self.pipeline.show_step(None)
        self.stage.show_step(None, [], 0)
        self.python.show_refs([])
        self.datapath.show_step(None, 0, 0)
        self.registers.show_state([0] * 32, set(), None)
        for rows in (self.symbols, self.generated, self.memory):
            rows.fill([], "")

    def _refresh_asm(self, duration):
        s, step = self.session, self.session.asm_step()
        self.editor.set_marks(step["line"], None, s.addresses(), s.breakpoints)
        self.pipeline.show_step(step)
        self.heading.setText(step["title"])
        self.sentence.setText(rich(step["text"]))
        self.stage.show_step(step, s.trace["asm"][: s.position + 1], min(duration, 900))
        self.python.show_refs(step["code"])
        self.symbols.fill([(name, f"{value:#06x}" if value >= 0 else str(value), "new" if now else "") for (name, value), now in s.past("symbols")], "Se llena en la pasada 1.")
        rows = [(w["addr"], f"{w['word']:08x}", now) for w, now in s.past("words")]
        rows += [(d["addr"], " ".join(f"{b:02x}" for b in d["bytes"][:6]) + (" …" if len(d["bytes"]) > 6 else ""), now) for d, now in s.past("data")]
        self.generated.fill([(f"{a:#06x}", text, "new" if now else "") for a, text, now in sorted(rows)], "Se llena en la pasada 2.")

    def _refresh_run(self, duration):
        s, run = self.session, self.session.trace["run"]
        done, upcoming = s.executed(), s.upcoming()
        self.editor.set_marks(done["line"] if done else None, upcoming["line"] if upcoming else None, s.addresses(), s.breakpoints)
        if done:
            source = re.split(r"#|//|;", s.trace["lines"][done["line"] - 1])[0].strip() if done["line"] else ""
            self.run_heading.setText(f'<span style="font-family:Hack,monospace">{escape(done["asm"])}</span>&nbsp;&nbsp;<span style="font-size:10pt;font-weight:400;color:{theme.MUTED}">línea {done["line"]}: {escape(source)}</span>')
            end = "" if upcoming else "<br>" + rich(REASONS.get(run["reason"], f"Se detuvo: {run['reason']}."))
            self.run_sentence.setText(rich(done["text"]) + end)
        else:
            self.run_heading.setText("Antes de empezar")
            self.run_sentence.setText("Todos los registros valen 0 y el PC apunta a la primera instrucción. Avanza un paso para ejecutarla.")
        self.datapath.show_step(done, upcoming["pc"] if upcoming else run["textBase"], duration)

        regs, memory = s.machine()
        read = set()
        if done and done["m"] not in ("ecall", "ebreak", "fence"):
            read |= {done["rs1"]} if done["fmt"] in "RISB" else set()
            read |= {done["rs2"]} if done["fmt"] in "RSB" else set()
        self.registers.show_state(regs, read, done["reg"]["n"] if done and done["reg"] else None)
        names = {v: n for n, v in run["symbols"].items() if v >= run["dataBase"]}
        rows = []
        for a in s.memory_rows():
            value = int.from_bytes(bytes(memory.get(a + k, 0) for k in range(4)), "little")
            state = ""
            if done and done["mem"] and done["mem"]["addr"] & ~3 == a:
                state = "new" if done["mem"]["kind"] == "store" else "read"
            pointer = "  ← sp" if regs[2] and regs[2] == a else ""
            text = f"{value:#x}" if self.registers.hexadecimal else str(value - (1 << 32) if value >> 31 else value)
            rows.append((f"{a:#06x}  {names.get(a, '')}{pointer}", text, state))
        self.memory.fill(rows, "El programa no usa memoria.")
