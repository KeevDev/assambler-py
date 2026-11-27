import unittest

from rv32i.errors import LineError
from rv32i.expressions import evaluate
from rv32i.parser import Immediate, Memory, Register, expect_operands, parse_line


def parse(text: str):
    return parse_line(1, text)


class Statements(unittest.TestCase):
    def test_labels_and_mnemonic(self):
        st = parse("a: b: ADD a0, a1, a2")
        self.assertEqual(st.labels, ["a", "b"])
        self.assertEqual(st.mnemonic, "add")
        self.assertEqual([type(op) for op in st.operands], [Register, Register, Register])

    def test_empty_line(self):
        self.assertIsNone(parse("   # nada"))
        self.assertEqual(parse("solo_etiqueta:").labels, ["solo_etiqueta"])

    def test_operand_kinds(self):
        rd, mem = parse("lw t0, %lo(var)(t1)").operands
        self.assertEqual(rd, Register(5, "t0"))
        self.assertIsInstance(mem, Memory)
        self.assertEqual(mem.base.number, 6)
        self.assertEqual(mem.text, "%lo(var)(t1)")
        self.assertEqual(parse("lw t0, (t1)").operands[1].text, "(t1)")
        self.assertIsInstance(parse("j end").operands[0], Immediate)

    def test_syntax_errors(self):
        for line, message in [
            ("add a0, a1,", "operando vacío"),
            ("add a0,, a1", "operando vacío"),
            ("add a0 a1", "coma"),
            ("lw a0, 4(5)", "registro entre paréntesis"),
            ("addi a0, a0, a1+4", "no se esperaba un registro"),
        ]:
            with self.subTest(line=line), self.assertRaisesRegex(LineError, message):
                parse(line)


class Expressions(unittest.TestCase):
    def value(self, text: str, symbols=None) -> int:
        return evaluate(parse(f"x {text}").operands[0].expr, symbols or {})

    def test_arithmetic(self):
        self.assertEqual(self.value("-5"), -5)
        self.assertEqual(self.value("array+8", {"array": 0x2000}), 0x2008)
        self.assertEqual(self.value("10 - -2 + 1"), 13)

    def test_hi_lo(self):
        self.assertEqual(self.value("%hi(0x12345FFF)"), 0x12346)
        self.assertEqual(self.value("%lo(0x12345FFF)"), -1)

    def test_undefined_symbol(self):
        with self.assertRaisesRegex(LineError, "símbolo no definido: nada"):
            self.value("nada")


class OperandShape(unittest.TestCase):
    def test_returns_matching_signature(self):
        self.assertEqual(expect_operands(parse("x a0, 4(sp)").operands, "rri", "rm"), "rm")

    def test_errors(self):
        with self.assertRaisesRegex(LineError, "se esperaban 3 operandos y hay 2"):
            expect_operands(parse("x a0, a1").operands, "rrr")
        with self.assertRaisesRegex(LineError, "registro inválido: 'q9'"):
            expect_operands(parse("x a0, q9").operands, "rr")


if __name__ == "__main__":
    unittest.main()
