from .errors import LineError
from .expressions import Num, check_range, evaluate, split_hi_lo, to_signed
from .parser import Immediate, Memory, Operand, Register, expect_operands

type BaseInstruction = tuple[str, list[Operand]]

ZERO = Register(0, "x0")
RA = Register(1, "ra")


def _imm(value: int) -> Immediate:
    return Immediate(Num(value), str(value))


def _at(reg: Register) -> Memory:
    return Memory(Num(0), reg, f"0({reg.text})")


# mnemónico -> (firma de operandos, expansión a instrucciones base)
_ALIASES = {
    "nop": ("", lambda o: [("addi", [ZERO, ZERO, _imm(0)])]),
    "mv": ("rr", lambda o: [("addi", [o[0], o[1], _imm(0)])]),
    "not": ("rr", lambda o: [("xori", [o[0], o[1], _imm(-1)])]),
    "neg": ("rr", lambda o: [("sub", [o[0], ZERO, o[1]])]),
    "seqz": ("rr", lambda o: [("sltiu", [o[0], o[1], _imm(1)])]),
    "snez": ("rr", lambda o: [("sltu", [o[0], ZERO, o[1]])]),
    "sltz": ("rr", lambda o: [("slt", [o[0], o[1], ZERO])]),
    "sgtz": ("rr", lambda o: [("slt", [o[0], ZERO, o[1]])]),
    "beqz": ("ri", lambda o: [("beq", [o[0], ZERO, o[1]])]),
    "bnez": ("ri", lambda o: [("bne", [o[0], ZERO, o[1]])]),
    "blez": ("ri", lambda o: [("bge", [ZERO, o[0], o[1]])]),
    "bgez": ("ri", lambda o: [("bge", [o[0], ZERO, o[1]])]),
    "bltz": ("ri", lambda o: [("blt", [o[0], ZERO, o[1]])]),
    "bgtz": ("ri", lambda o: [("blt", [ZERO, o[0], o[1]])]),
    "bgt": ("rri", lambda o: [("blt", [o[1], o[0], o[2]])]),
    "ble": ("rri", lambda o: [("bge", [o[1], o[0], o[2]])]),
    "bgtu": ("rri", lambda o: [("bltu", [o[1], o[0], o[2]])]),
    "bleu": ("rri", lambda o: [("bgeu", [o[1], o[0], o[2]])]),
    "j": ("i", lambda o: [("jal", [ZERO, o[0]])]),
    "jr": ("r", lambda o: [("jalr", [ZERO, _at(o[0])])]),
    "ret": ("", lambda o: [("jalr", [ZERO, _at(RA)])]),
    "call": ("i", lambda o: [("jal", [RA, o[0]])]),
    "tail": ("i", lambda o: [("jal", [ZERO, o[0]])]),
}

PSEUDO = set(_ALIASES) | {"li", "la"}


def count(mnemonic: str, ops: list[Operand], symbols: dict[str, int]) -> int:
    if mnemonic == "li":
        expect_operands(ops, "ri")
        try:
            value = evaluate(ops[1].expr, symbols)
        except LineError as e:
            raise LineError(f"{e} (li necesita un valor ya definido; para direcciones use la)") from None
        return len(_li(ops[0], value))
    if mnemonic == "la":
        return 2
    return 1


def expand(mnemonic: str, ops: list[Operand], pc: int, symbols: dict[str, int]) -> list[BaseInstruction]:
    if mnemonic == "li":
        expect_operands(ops, "ri")
        return _li(ops[0], evaluate(ops[1].expr, symbols))
    if mnemonic == "la":
        expect_operands(ops, "ri")
        rd = ops[0]
        hi, lo = split_hi_lo(evaluate(ops[1].expr, symbols) - pc)
        return [("auipc", [rd, _imm(hi)]), ("addi", [rd, rd, _imm(lo)])]
    signature, expansion = _ALIASES[mnemonic]
    expect_operands(ops, signature)
    return expansion(ops)


def _li(rd: Register, value: int) -> list[BaseInstruction]:
    check_range(value, -(1 << 31), (1 << 32) - 1, "valor de li")
    value = to_signed(value & 0xFFFFFFFF, 32)
    if -2048 <= value <= 2047:
        return [("addi", [rd, ZERO, _imm(value)])]
    hi, lo = split_hi_lo(value)
    instructions = [("lui", [rd, _imm(hi)])]
    if lo:
        instructions.append(("addi", [rd, rd, _imm(lo)]))
    return instructions
