from . import isa
from .errors import LineError
from .expressions import Sym, check_range, evaluate
from .parser import Immediate, Memory, Operand, expect_operands

BASE = (
    set(isa.R_TYPE) | set(isa.ARITH_IMM) | set(isa.SHIFT_IMM) | set(isa.LOADS)
    | set(isa.STORES) | set(isa.BRANCHES)
    | {"jal", "jalr", "lui", "auipc", "ecall", "ebreak", "fence"}
)


def encode(m: str, ops: list[Operand], pc: int, symbols: dict[str, int]) -> int:
    s = symbols

    if m in isa.R_TYPE:
        expect_operands(ops, "rrr")
        funct3, funct7 = isa.R_TYPE[m]
        return isa.r_type(isa.OP, ops[0].number, funct3, ops[1].number, ops[2].number, funct7)

    if m in isa.ARITH_IMM:
        expect_operands(ops, "rri")
        return isa.i_type(isa.OP_IMM, ops[0].number, isa.ARITH_IMM[m], ops[1].number, _signed(ops[2], s, 12))

    if m in isa.SHIFT_IMM:
        expect_operands(ops, "rri")
        funct3, funct7 = isa.SHIFT_IMM[m]
        shamt = check_range(evaluate(ops[2].expr, s), 0, 31, "desplazamiento")
        return isa.i_type(isa.OP_IMM, ops[0].number, funct3, ops[1].number, funct7 << 5 | shamt)

    if m in isa.LOADS:
        expect_operands(ops, "rm")
        return isa.i_type(isa.LOAD, ops[0].number, isa.LOADS[m], ops[1].base.number, _offset(ops[1], s))

    if m in isa.STORES:
        expect_operands(ops, "rm")
        return isa.s_type(isa.STORE, isa.STORES[m], ops[1].base.number, ops[0].number, _offset(ops[1], s))

    if m in isa.BRANCHES:
        expect_operands(ops, "rri")
        offset = _pc_offset(ops[2], pc, s, 13)
        return isa.b_type(isa.BRANCH, isa.BRANCHES[m], ops[0].number, ops[1].number, offset)

    if m == "jal":
        if expect_operands(ops, "ri", "i") == "i":  # jal etiqueta  ->  jal ra, etiqueta
            return isa.j_type(isa.JAL, 1, _pc_offset(ops[0], pc, s, 21))
        return isa.j_type(isa.JAL, ops[0].number, _pc_offset(ops[1], pc, s, 21))

    if m == "jalr":
        match expect_operands(ops, "rm", "rri", "r"):
            case "rm":
                rd, rs1, imm = ops[0].number, ops[1].base.number, _offset(ops[1], s)
            case "rri":
                rd, rs1, imm = ops[0].number, ops[1].number, _signed(ops[2], s, 12)
            case _:  # jalr rs1  ->  jalr ra, 0(rs1)
                rd, rs1, imm = 1, ops[0].number, 0
        return isa.i_type(isa.JALR, rd, 0b000, rs1, imm)

    if m in ("lui", "auipc"):
        expect_operands(ops, "ri")
        imm = check_range(evaluate(ops[1].expr, s), 0, 0xFFFFF, "inmediato de 20 bits")
        return isa.u_type(isa.LUI if m == "lui" else isa.AUIPC, ops[0].number, imm)

    if m == "ecall":
        expect_operands(ops, "")
        return isa.ECALL

    if m == "ebreak":
        expect_operands(ops, "")
        return isa.EBREAK

    if m == "fence":
        if expect_operands(ops, "", "ii") == "":
            pred = succ = 0b1111  # fence  =  fence iorw, iorw
        else:
            pred, succ = _fence_bits(ops[0]), _fence_bits(ops[1])
        return isa.i_type(isa.MISC_MEM, 0, 0b000, 0, pred << 4 | succ)

    raise LineError(f"instrucción desconocida: {m}")


def _signed(op: Immediate, s: dict[str, int], bits: int) -> int:
    limit = 1 << bits - 1
    return check_range(evaluate(op.expr, s), -limit, limit - 1, f"inmediato de {bits} bits")


def _offset(op: Memory, s: dict[str, int]) -> int:
    return check_range(evaluate(op.offset, s), -2048, 2047, "desplazamiento de 12 bits")


def _pc_offset(op: Immediate, pc: int, s: dict[str, int], bits: int) -> int:
    distance = evaluate(op.expr, s) - pc
    if distance % 2:
        raise LineError(f"el destino del salto debe ser par: {op.text}")
    limit = 1 << bits - 1
    return check_range(distance, -limit, limit - 2, "distancia del salto")


def _fence_bits(op: Immediate) -> int:
    letters = op.text.lower()
    if not isinstance(op.expr, Sym) or set(letters) - set("iorw"):
        raise LineError(f"operando de fence inválido: {op.text!r}")
    return sum(bit for letter, bit in zip("iorw", (8, 4, 2, 1)) if letter in letters)
