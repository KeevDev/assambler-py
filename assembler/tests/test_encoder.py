import unittest

from rv32i.encoder import encode
from rv32i.errors import LineError
from rv32i.parser import parse_line

# Valores de referencia calculados con un codificador independiente (cadenas de bits
# según la tabla del manual), no con rv32i/isa.py.


def enc(text: str, pc: int = 0, symbols: dict[str, int] | None = None) -> int:
    st = parse_line(1, text)
    return encode(st.mnemonic, st.operands, pc, symbols or {})


class FormatTest(unittest.TestCase):
    def assert_words(self, cases: dict[str, int], pc: int = 0):
        for text, word in cases.items():
            with self.subTest(text):
                self.assertEqual(enc(text, pc), word, f"{enc(text, pc):#010x} != {word:#010x}")

    def assert_error(self, text: str, message: str, pc: int = 0):
        with self.subTest(text), self.assertRaisesRegex(LineError, message):
            enc(text, pc)


class RType(FormatTest):
    def test_all_instructions(self):
        # rd = x3, rs1 = x1, rs2 = x2: solo cambian funct3 y funct7
        self.assert_words({
            "add  x3, x1, x2": 0x002081B3,
            "sub  x3, x1, x2": 0x402081B3,
            "sll  x3, x1, x2": 0x002091B3,
            "slt  x3, x1, x2": 0x0020A1B3,
            "sltu x3, x1, x2": 0x0020B1B3,
            "xor  x3, x1, x2": 0x0020C1B3,
            "srl  x3, x1, x2": 0x0020D1B3,
            "sra  x3, x1, x2": 0x4020D1B3,
            "or   x3, x1, x2": 0x0020E1B3,
            "and  x3, x1, x2": 0x0020F1B3,
        })

    def test_register_fields(self):
        self.assert_words({
            "add x31, x31, x31": 0x01FF8FB3,
            "and t2, t0, t1": 0x0062F3B3,
            "sra a0, a1, a2": 0x40C5D533,
        })

    def test_errors(self):
        self.assert_error("add x3, x1", "se esperaban 3 operandos")
        self.assert_error("add x3, x1, 5", "registro inválido")


class ITypeArithmetic(FormatTest):
    def test_all_instructions(self):
        self.assert_words({
            "addi  x1, x2, 5": 0x00510093,
            "slti  x1, x2, 5": 0x00512093,
            "sltiu x1, x2, 5": 0x00513093,
            "xori  x1, x2, 5": 0x00514093,
            "ori   x1, x2, 5": 0x00516093,
            "andi  x1, x2, 5": 0x00517093,
        })

    def test_immediate_limits(self):
        self.assert_words({
            "addi x1, x2, -2048": 0x80010093,
            "addi x1, x2, 2047": 0x7FF10093,
            "addi x1, x1, -1": 0xFFF08093,
        })

    def test_errors(self):
        self.assert_error("addi x1, x2, 2048", "inmediato de 12 bits fuera de rango")
        self.assert_error("addi x1, x2, -2049", "inmediato de 12 bits fuera de rango")


class ITypeShift(FormatTest):
    def test_all_instructions(self):
        self.assert_words({
            "slli x1, x2, 3": 0x00311093,
            "srli x1, x2, 3": 0x00315093,
            "srai x1, x2, 3": 0x40315093,  # funct7 = 0100000 en los bits altos del inmediato
        })

    def test_shamt_limits(self):
        self.assert_words({"slli x1, x2, 0": 0x00011093, "slli x1, x2, 31": 0x01F11093})

    def test_errors(self):
        self.assert_error("slli x1, x2, 32", "fuera de rango")
        self.assert_error("srai x1, x2, -1", "fuera de rango")


class ITypeLoad(FormatTest):
    def test_all_instructions(self):
        self.assert_words({
            "lb  x1, 8(x2)": 0x00810083,
            "lh  x1, 8(x2)": 0x00811083,
            "lw  x1, 8(x2)": 0x00812083,
            "lbu x1, 8(x2)": 0x00814083,
            "lhu x1, 8(x2)": 0x00815083,
        })

    def test_offsets(self):
        self.assert_words({
            "lw x1, -4(x2)": 0xFFC12083,
            "lw x1, (x2)": 0x00012083,
            "lbu a0, 0(sp)": 0x00014503,
        })

    def test_errors(self):
        self.assert_error("lw x1, 2048(x2)", "desplazamiento de 12 bits fuera de rango")
        self.assert_error("lw x1, x2", "desplazamiento\\(registro\\)")


class ITypeJalr(FormatTest):
    def test_forms(self):
        self.assert_words({
            "jalr x1, 8(x2)": 0x008100E7,
            "jalr x1, x2, 8": 0x008100E7,
            "jalr x1, -2048(x2)": 0x800100E7,
            "jalr x0, 0(x1)": 0x00008067,
        })
        self.assertEqual(enc("jalr t0"), enc("jalr ra, 0(t0)"))

    def test_errors(self):
        self.assert_error("jalr x1, 2048(x2)", "fuera de rango")


class SType(FormatTest):
    def test_all_instructions(self):
        # rs2 = x1 (dato), rs1 = x2 (base)
        self.assert_words({
            "sb x1, 8(x2)": 0x00110423,
            "sh x1, 8(x2)": 0x00111423,
            "sw x1, 8(x2)": 0x00112423,
        })

    def test_split_immediate(self):
        # imm[11:5] va en los bits 31..25 e imm[4:0] en los bits 11..7
        self.assert_words({
            "sw x1, -2048(x2)": 0x80112023,
            "sw x1, 2047(x2)": 0x7E112FA3,
            "sw x1, -1(x2)": 0xFE112FA3,
            "sb a0, -1(sp)": 0xFEA10FA3,
        })

    def test_errors(self):
        self.assert_error("sw x1, -2049(x2)", "fuera de rango")
        self.assert_error("sw x1, 8", "desplazamiento\\(registro\\)")


class BType(FormatTest):
    def test_all_instructions(self):
        # rs1 = x1, rs2 = x2, salto de +8
        self.assert_words({
            "beq  x1, x2, 8": 0x00208463,
            "bne  x1, x2, 8": 0x00209463,
            "blt  x1, x2, 8": 0x0020C463,
            "bge  x1, x2, 8": 0x0020D463,
            "bltu x1, x2, 8": 0x0020E463,
            "bgeu x1, x2, 8": 0x0020F463,
        })

    def test_scrambled_immediate(self):
        self.assert_words({"beq x1, x2, 4094": 0x7E208FE3, "beq x1, x2, 2048": 0x002080E3})  # bit 11 va al bit 7
        self.assert_words({"beq x1, x2, 0": 0x80208063}, pc=4096)  # salto de -4096
        self.assert_words({"beq x1, x2, 4092": 0xFE208EE3}, pc=4096)  # salto de -4

    def test_label_target(self):
        self.assertEqual(enc("bne t0, x0, loop", pc=8, symbols={"loop": 4}), 0xFE029EE3)

    def test_errors(self):
        self.assert_error("beq x1, x2, 4096", "distancia del salto fuera de rango")
        self.assert_error("beq x1, x2, 0", "distancia del salto fuera de rango", pc=4098)
        self.assert_error("beq x1, x2, 3", "debe ser par")


class UType(FormatTest):
    def test_all_instructions(self):
        self.assert_words({
            "lui   x1, 0x12345": 0x123450B7,
            "auipc x1, 0x12345": 0x12345097,
        })

    def test_immediate_limits(self):
        self.assert_words({"lui x1, 0": 0x000000B7, "lui x1, 0xFFFFF": 0xFFFFF0B7})

    def test_errors(self):
        self.assert_error("lui x1, 0x100000", "inmediato de 20 bits fuera de rango")
        self.assert_error("lui x1, -1", "inmediato de 20 bits fuera de rango")


class JType(FormatTest):
    def test_jal(self):
        self.assert_words({
            "jal x1, 8": 0x008000EF,
            "jal x0, 2048": 0x0010006F,  # bit 11 va al bit 20
            "jal x0, 0xFFFFE": 0x7FFFF06F,  # salto máximo hacia adelante
        })
        self.assert_words({"jal x0, 0": 0x8000006F}, pc=0x100000)  # salto máximo hacia atrás
        self.assert_words({"jal x0, 0": 0xFF9FF06F}, pc=8)  # salto de -8

    def test_label_target(self):
        self.assertEqual(enc("jal end", symbols={"end": 8}), enc("jal ra, 8"))

    def test_errors(self):
        self.assert_error("jal x0, 0x100000", "distancia del salto fuera de rango")
        self.assert_error("jal x0, 6", "debe ser par", pc=1)


class System(FormatTest):
    def test_all_instructions(self):
        self.assert_words({
            "ecall": 0x00000073,
            "ebreak": 0x00100073,
            "fence": 0x0FF0000F,
            "fence iorw, iorw": 0x0FF0000F,
        })

    def test_errors(self):
        self.assert_error("ecall x1", "se esperaban 0 operandos")
        self.assert_error("fence ab, rw", "operando de fence inválido")


class Registers(FormatTest):
    def test_abi_names(self):
        self.assertEqual(enc("add zero, ra, sp"), enc("add x0, x1, x2"))
        self.assertEqual(enc("addi fp, s0, 0"), enc("addi x8, x8, 0"))


if __name__ == "__main__":
    unittest.main()
