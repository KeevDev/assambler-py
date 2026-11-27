from .errors import LineError
from .expressions import check_range, evaluate
from .parser import Operand, expect_operands

NOP = 0x00000013

SECTIONS = {".text": "text", ".data": "data"}
SYMBOL_DEFINITIONS = {".equ", ".set"}
_DATA_SIZES = {".word": 4, ".half": 2, ".byte": 1}
_IGNORED = {".globl", ".global", ".section"}


def size(name: str, ops: list[Operand], offset: int, symbols: dict[str, int]) -> int:
    if name in _DATA_SIZES:
        expect_operands(ops, "i" * len(ops))
        return _DATA_SIZES[name] * len(ops)
    if name in (".space", ".zero"):
        expect_operands(ops, "i")
        return check_range(evaluate(ops[0].expr, symbols), 0, 1 << 24, "tamaño de .space")
    if name == ".align":
        expect_operands(ops, "i")
        return -offset % (1 << check_range(evaluate(ops[0].expr, symbols), 0, 12, "alineación"))
    if name in _IGNORED:
        return 0
    raise LineError(f"directiva desconocida: {name}")


def emit(name: str, ops: list[Operand], offset: int, section: str, symbols: dict[str, int]) -> bytes:
    if name in _DATA_SIZES:
        n = _DATA_SIZES[name]
        bits = 8 * n
        out = bytearray()
        for op in ops:
            value = check_range(evaluate(op.expr, symbols), -(1 << bits - 1), (1 << bits) - 1, name)
            out += (value & ((1 << bits) - 1)).to_bytes(n, "little")
        return bytes(out)
    if name in (".space", ".zero"):
        return bytes(evaluate(ops[0].expr, symbols))
    if name == ".align":
        padding = -offset % (1 << evaluate(ops[0].expr, symbols))
        if section == "text" and offset % 4 == 0:
            return NOP.to_bytes(4, "little") * (padding // 4)
        return bytes(padding)
    return b""
