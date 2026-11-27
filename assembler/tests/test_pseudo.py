import unittest

from rv32i.encoder import encode
from rv32i.parser import parse_line
from rv32i.pseudo import expand


def words(text: str, pc: int = 0, symbols: dict[str, int] | None = None) -> list[int]:
    st = parse_line(1, text)
    expansion = expand(st.mnemonic, st.operands, pc, symbols or {})
    return [encode(m, ops, pc + 4 * k, symbols or {}) for k, (m, ops) in enumerate(expansion)]


def base(text: str) -> int:
    st = parse_line(1, text)
    return encode(st.mnemonic, st.operands, 0, {})


class Pseudo(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(words("nop"), [0x00000013])
        self.assertEqual(words("ret"), [0x00008067])
        self.assertEqual(words("mv a0, a1"), [base("addi a0, a1, 0")])
        self.assertEqual(words("not a0, a1"), [base("xori a0, a1, -1")])
        self.assertEqual(words("neg a0, a1"), [base("sub a0, x0, a1")])
        self.assertEqual(words("jr t0"), [base("jalr x0, 0(t0)")])
        self.assertEqual(words("bgt a0, a1, 0"), [base("blt a1, a0, 0")])
        self.assertEqual(words("call 0"), [base("jal ra, 0")])

    def test_small_li_uses_one_instruction(self):
        self.assertEqual(words("li a0, -5"), [base("addi a0, x0, -5")])

    def test_large_li_uses_lui_and_addi(self):
        self.assertEqual(words("li x5, 0x12345678"), [0x123452B7, 0x67828293])
        # parte baja 0xFFF = -1 obliga a subir la parte alta en uno
        self.assertEqual(words("li x5, 0x12345FFF"), [0x123462B7, 0xFFF28293])
        self.assertEqual(words("li a0, 0x10000"), [base("lui a0, 0x10")])
        self.assertEqual(words("li a0, 0xFFFFFFFF"), [base("addi a0, x0, -1")])

    def test_la_is_pc_relative(self):
        # 0x2000 - 4 = 0x1FFC -> alto 2, bajo -4
        self.assertEqual(words("la a0, value", pc=4, symbols={"value": 0x2000}), [base("auipc a0, 2"), base("addi a0, a0, -4")])


if __name__ == "__main__":
    unittest.main()
