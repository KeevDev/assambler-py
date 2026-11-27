from dataclasses import dataclass

from . import directives, encoder, isa, pseudo
from .errors import LineError
from .expressions import Sym, evaluate
from .parser import Operand, Statement, expect_operands


@dataclass
class Placement:
    statement: Statement
    section: str
    offset: int  # desde el inicio de la sección
    size: int


def layout(
    statements: list[Statement], bases: dict[str, int], errors: list[tuple[int, Exception]]
) -> tuple[dict[str, int], list[Placement]]:
    symbols: dict[str, int] = {}
    placements: list[Placement] = []
    section = "text"
    counter = {"text": 0, "data": 0}
    for st in statements:
        try:
            for label in st.labels:
                _define(symbols, label, bases[section] + counter[section])
            m = st.mnemonic
            if m is None:
                continue
            if m in directives.SECTIONS:
                section = directives.SECTIONS[m]
                continue
            if m in directives.SYMBOL_DEFINITIONS:
                _define_constant(st.operands, symbols)
                continue
            size = _size(m, st.operands, counter[section], symbols)
            placements.append(Placement(st, section, counter[section], size))
            counter[section] += size
        except LineError as e:
            errors.append((st.number, e))
    return symbols, placements


def _size(m: str, ops: list[Operand], offset: int, symbols: dict[str, int]) -> int:
    if m.startswith("."):
        return directives.size(m, ops, offset, symbols)
    if offset % 4:
        raise LineError("instrucción en una dirección que no es múltiplo de 4 (use .align 2)")
    if m in pseudo.PSEUDO:
        return 4 * pseudo.count(m, ops, symbols)
    if m in encoder.BASE:
        return 4
    raise LineError(f"instrucción desconocida: {m}")


def _define_constant(ops: list[Operand], symbols: dict[str, int]) -> None:
    expect_operands(ops, "ii")
    if not isinstance(ops[0].expr, Sym):
        raise LineError(f".equ necesita un nombre: {ops[0].text!r}")
    _define(symbols, ops[0].expr.name, evaluate(ops[1].expr, symbols))


def _define(symbols: dict[str, int], name: str, value: int) -> None:
    if name.lower() in isa.REGISTERS:
        raise LineError(f"{name} es el nombre de un registro")
    if name in symbols:
        raise LineError(f"símbolo definido dos veces: {name}")
    symbols[name] = value
