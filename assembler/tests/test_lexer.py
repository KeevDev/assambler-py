import unittest

from rv32i.errors import LineError
from rv32i.lexer import tokenize


def kinds(text: str) -> list[str]:
    return [t.kind for t in tokenize(text)]


class Lexer(unittest.TestCase):
    def test_instruction(self):
        self.assertEqual(kinds("loop: lw a0, -8(sp)"), ["ident", ":", "ident", "register", ",", "-", "number", "(", "register", ")"])

    def test_registers_by_number_and_abi_name(self):
        self.assertEqual([t.value for t in tokenize("x5 t0 ZERO fp")], [5, 5, 0, 8])

    def test_numbers(self):
        self.assertEqual([t.value for t in tokenize("10 0x1F 0b101 'a' '\\n'")], [10, 31, 5, 97, 10])

    def test_comments(self):
        for line in ("nop # x", "nop // x", "nop ; x"):
            self.assertEqual(kinds(line), ["ident"])
        self.assertEqual(tokenize("   # solo comentario"), [])

    def test_reloc_and_directive(self):
        self.assertEqual(kinds(".word %lo(x)"), ["ident", "reloc", "(", "ident", ")"])

    def test_unexpected_character(self):
        with self.assertRaisesRegex(LineError, "carácter inesperado"):
            tokenize("addi a0, a0, @")


if __name__ == "__main__":
    unittest.main()
