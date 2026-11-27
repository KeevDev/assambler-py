import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "assembler"), str(ROOT / "debugger")]

from rv32i import assemble
from simulator import MASK, disassemble, run
from trace import build


def regs(source: str) -> list[int]:
    return run(assemble(source + "\nebreak"))[2].regs


def a0(source: str) -> int:
    return regs(source)[10]


class Instructions(unittest.TestCase):
    def test_arithmetic(self):
        for op, expected in {
            "add": 4, "sub": -16 & MASK, "xor": -16 & MASK, "or": -6 & MASK, "and": 10 & -6,
            "slt": 1, "sltu": 0, "sll": -6 << 10 & MASK, "srl": (-6 & MASK) >> 10, "sra": -1 & MASK,
        }.items():
            with self.subTest(op):
                self.assertEqual(a0(f"li t0, -6\nli t1, 10\n{op} a0, t0, t1"), expected)

    def test_immediates(self):
        for text, expected in {
            "addi a0, t0, 5": -1 & MASK, "slti a0, t0, -5": 1, "sltiu a0, t0, -5": 1, "xori a0, t0, -1": 5,
            "ori a0, t0, 1": -5 & MASK, "andi a0, t0, 15": 10, "slli a0, t0, 2": -24 & MASK,
            "srli a0, t0, 28": 15, "srai a0, t0, 1": -3 & MASK,
        }.items():
            with self.subTest(text):
                self.assertEqual(a0(f"li t0, -6\n{text}"), expected)

    def test_loads_and_stores(self):
        data = ".data\nv: .word 0x8081F2F3\n.text\nla t0, v\n"
        for op, expected in {"lb": 0xFFFFFFF3, "lbu": 0xF3, "lh": 0xFFFFF2F3, "lhu": 0xF2F3, "lw": 0x8081F2F3}.items():
            with self.subTest(op):
                self.assertEqual(a0(f"{data}{op} a0, 0(t0)"), expected)
        for op, expected in {"sb": 0x8081F278, "sh": 0x80815678, "sw": 0x12345678}.items():
            with self.subTest(op):
                self.assertEqual(a0(f"{data}li t1, 0x12345678\n{op} t1, 0(t0)\nlw a0, 0(t0)"), expected)

    def test_branches(self):
        # -1 es menor con signo y mayor sin signo
        taken = {"beq": 0, "bne": 1, "blt": 1, "bge": 0, "bltu": 0, "bgeu": 1}
        for op, expected in taken.items():
            with self.subTest(op):
                source = f"li a0, 1\nli t0, -1\nli t1, 1\n{op} t0, t1, end\nli a0, 0\nend: nop"
                self.assertEqual(a0(source), expected)

    def test_jumps_and_upper(self):
        self.assertEqual(a0("lui a0, 0x12345"), 0x12345000)
        self.assertEqual(a0("nop\nauipc a0, 1"), 0x1004)
        self.assertEqual(regs("call f\nebreak\nf: li a0, 9\nret")[10], 9)
        self.assertEqual(a0("li x0, 5\nmv a0, x0"), 0)

    def test_disassemble(self):
        for text in ("add a0, a1, a2", "addi t1, t1, -1", "srai a0, a0, 3", "lw t2, 0(t0)", "sw a0, -4(sp)",
                     "bne t1, zero, 0x10", "jal ra, 0x8", "jalr zero, 0(ra)", "lui a0, 0xfffff", "ecall", "fence"):
            with self.subTest(text):
                word = int.from_bytes(assemble(text).text, "little")
                self.assertEqual(disassemble(word), text)


class Programs(unittest.TestCase):
    def test_examples(self):
        for path, reg, expected in [("assembler/examples/sum.asm", 10, 150), ("assembler/examples/fibonacci.asm", 10, 55), ("debugger/examples/formats.asm", 12, 12)]:
            with self.subTest(path):
                steps, reason, machine = run(assemble((ROOT / path).read_text()))
                self.assertEqual(reason, "loop")
                self.assertEqual(machine.regs[reg], expected)

    def test_stops(self):
        self.assertIn("salió", run(assemble("nop"))[1])
        self.assertIn("límite", run(assemble("a: nop\nj a"), limit=10)[1])
        self.assertIn("ilegal", run(assemble(".word 0"))[1])


class Trace(unittest.TestCase):
    def test_matches_the_assembler(self):
        for path in ("assembler/examples/sum.asm", "assembler/examples/fibonacci.asm", "debugger/examples/formats.asm"):
            with self.subTest(path):
                source = (ROOT / path).read_text()
                t = build(source)
                program = assemble(source)
                words = [w for s in t["asm"] for w in s.get("words", [])]
                self.assertEqual([(w["addr"], w["word"]) for w in words], [row[:2] for row in program.listing])
                symbols = dict(pair for s in t["asm"] for pair in s.get("symbols", []))
                self.assertEqual(symbols, program.symbols)
                data = b"".join(bytes(d["bytes"]) for s in t["asm"] for d in s.get("data", []) if d["section"] == "data")
                self.assertEqual(data, bytes(program.data))

    def test_steps_can_be_undone(self):
        program = assemble((ROOT / "assembler/examples/fibonacci.asm").read_text())
        steps, _, machine = run(program)
        values = list(machine.regs)
        for s in reversed(steps):
            if s["reg"]:
                self.assertEqual(values[s["reg"]["n"]], s["reg"]["new"])
                values[s["reg"]["n"]] = s["reg"]["old"]
        self.assertEqual(values, [0] * 32)

    def test_errors(self):
        t = build("add a0, a1\nj nowhere")
        self.assertEqual([e["line"] for e in t["errors"]], [1, 2])


if __name__ == "__main__":
    unittest.main()
