from dataclasses import dataclass

from .errors import LineError


@dataclass(frozen=True)
class Num:
    value: int


@dataclass(frozen=True)
class Sym:
    name: str


@dataclass(frozen=True)
class Neg:
    operand: "Expr"


@dataclass(frozen=True)
class Add:
    left: "Expr"
    right: "Expr"


@dataclass(frozen=True)
class Reloc:
    kind: str
    operand: "Expr"


type Expr = Num | Sym | Neg | Add | Reloc


def evaluate(expr: Expr, symbols: dict[str, int]) -> int:
    match expr:
        case Num(value):
            return value
        case Sym(name):
            if name not in symbols:
                raise LineError(f"símbolo no definido: {name}")
            return symbols[name]
        case Neg(operand):
            return -evaluate(operand, symbols)
        case Add(left, right):
            return evaluate(left, symbols) + evaluate(right, symbols)
        case Reloc(kind, operand):
            hi, lo = split_hi_lo(evaluate(operand, symbols))
            return hi if kind == "hi" else lo


def split_hi_lo(value: int) -> tuple[int, int]:
    lo = to_signed(value & 0xFFF, 12)
    return (value - lo) >> 12 & 0xFFFFF, lo


def to_signed(value: int, bits: int) -> int:
    return value - (1 << bits) if value & (1 << bits - 1) else value


def check_range(value: int, low: int, high: int, what: str) -> int:
    if not low <= value <= high:
        raise LineError(f"{what} fuera de rango: {value} (debe estar entre {low} y {high})")
    return value
