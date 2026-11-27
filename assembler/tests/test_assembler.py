import unittest

from rv32i import AssemblyError, assemble
from rv32i.output import to_bits, to_hex, words


def code(source: str) -> list[int]:
    return words(assemble(source).text)


class Labels(unittest.TestCase):
    def test_forward_and_backward_jumps(self):
        source = """
        start:  addi t0, x0, 3
        loop:   addi t0, t0, -1
                bnez t0, loop       # -4
                j end               # +8
                nop
        end:    j start             # -20
        """
        p = code(source)
        self.assertEqual(p[2], 0xFE029EE3)
        self.assertEqual(p[3], 0x0080006F)
        self.assertEqual(p[5], 0xFEDFF06F)

    def test_multiple_labels_and_comments(self):
        program = assemble("a: b: nop ; uno\n// solo comentario\nc:\n  nop # dos")
        self.assertEqual(program.symbols, {"a": 0, "b": 0, "c": 4})

    def test_text_base(self):
        program = assemble("nop\nend: j end", text_base=0x100)
        self.assertEqual(program.symbols["end"], 0x104)
        self.assertEqual(words(program.text)[1], 0x0000006F)

    def test_la_to_data_label(self):
        program = assemble(".data\nvalue: .word 7\n.text\nnop\nla a0, value")
        self.assertEqual(words(program.text)[1:], [0x00002517, 0xFFC50513])  # auipc a0, 2 / addi a0, a0, -4

    def test_hi_lo_with_equ(self):
        p = code(".equ ADDR, 0x12345FFF\nlui t0, %hi(ADDR)\nlw t1, %lo(ADDR)(t0)")
        self.assertEqual(p, [0x123462B7, 0xFFF2A303])  # lui t0, 0x12346 / lw t1, -1(t0)


class Directives(unittest.TestCase):
    def test_data(self):
        program = assemble(".data\nw: .word 1, -1\nh: .half 0x1234\nb: .byte 1, 2\n.align 2\nend: .word w")
        self.assertEqual(program.symbols, {"w": 0x2000, "h": 0x2008, "b": 0x200A, "end": 0x200C})
        self.assertEqual(words(program.data), [1, 0xFFFFFFFF, 0x02011234, 0x2000])

    def test_space_and_equ(self):
        program = assemble(".equ N, 3\n.data\nbuf: .space N+5\nx: .word N")
        self.assertEqual(program.symbols["x"], 0x2008)

    def test_align_in_text_pads_with_nop(self):
        self.assertEqual(code("nop\n.align 3\nebreak"), [0x13, 0x13, 0x00100073])


class Errors(unittest.TestCase):
    def errors(self, source: str) -> list[str]:
        with self.assertRaises(AssemblyError) as ctx:
            assemble(source)
        return ctx.exception.errors

    def test_reports_all_sorted_by_line(self):
        errors = self.errors("nop\nmult a0, a1, a2\naddi a0, a0, 5000\nj nowhere\nadd a0, a1, q9\naddi a0, @")
        self.assertEqual(len(errors), 5)
        self.assertIn("línea 2: instrucción desconocida: mult", errors[0])
        self.assertIn("línea 3: inmediato de 12 bits fuera de rango", errors[1])
        self.assertIn("línea 4: símbolo no definido: nowhere", errors[2])
        self.assertIn("línea 5: registro inválido", errors[3])
        self.assertIn("línea 6: carácter inesperado", errors[4])

    def test_duplicate_label(self):
        self.assertIn("definido dos veces", self.errors("a: nop\na: nop")[0])

    def test_label_with_register_name(self):
        self.assertIn("nombre de un registro", self.errors("t0: nop")[0])

    def test_operands(self):
        self.assertIn("se esperaban 3 operandos", self.errors("add a0, a1")[0])
        self.assertIn("operando vacío", self.errors("add a0, a1,")[0])
        self.assertIn("desplazamiento(registro)", self.errors("lw a0, a1")[0])

    def test_li_with_label_suggests_la(self):
        self.assertIn("use la", self.errors("li a0, later\nlater: nop")[0])

    def test_misaligned_instruction(self):
        self.assertIn("múltiplo de 4", self.errors(".byte 1\nnop")[0])


class Output(unittest.TestCase):
    def test_formats(self):
        program = assemble("addi x1, x0, 5\nebreak")
        self.assertEqual(to_hex(program.text), "00500093\n00100073\n")
        self.assertEqual(to_bits(program.text).splitlines()[0], "00000000010100000000000010010011")


if __name__ == "__main__":
    unittest.main()
