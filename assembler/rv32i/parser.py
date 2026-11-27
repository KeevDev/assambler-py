from dataclasses import dataclass, field

from .errors import LineError
from .expressions import Add, Expr, Neg, Num, Reloc, Sym
from .lexer import Token, tokenize


@dataclass(frozen=True)
class Register:
    number: int
    text: str


@dataclass(frozen=True)
class Immediate:
    expr: Expr
    text: str


@dataclass(frozen=True)
class Memory:
    offset: Expr
    base: Register
    text: str


type Operand = Register | Immediate | Memory


@dataclass
class Statement:
    number: int
    text: str
    labels: list[str] = field(default_factory=list)
    mnemonic: str | None = None
    operands: list[Operand] = field(default_factory=list)


def parse_line(number: int, text: str) -> Statement | None:
    c = _Cursor(tokenize(text), text)
    statement = Statement(number, text)
    while c.at("ident", "register") and c.at(":", offset=1):
        statement.labels.append(c.next().text)
        c.next()
    if not c.done():
        statement.mnemonic = c.expect("ident", "se esperaba una instrucción o directiva").text.lower()
        while not c.done():
            if c.at(","):
                raise LineError("hay un operando vacío (¿coma de más?)")
            statement.operands.append(_operand(c))
            if not c.done():
                c.expect(",", "se esperaba una coma entre operandos")
                if c.done():
                    raise LineError("hay un operando vacío (¿coma de más?)")
    if statement.labels or statement.mnemonic:
        return statement
    return None


_KINDS = {"r": Register, "i": Immediate, "m": Memory}


def expect_operands(ops: list[Operand], *signatures: str) -> str:
    candidates = [s for s in signatures if len(s) == len(ops)]
    if not candidates:
        counts = " o ".join(str(n) for n in sorted({len(s) for s in signatures}))
        raise LineError(f"se esperaban {counts} operandos y hay {len(ops)}")
    for signature in candidates:
        if all(isinstance(op, _KINDS[k]) for op, k in zip(ops, signature)):
            return signature
    for op, k in zip(ops, candidates[0]):
        if not isinstance(op, _KINDS[k]):
            raise LineError(_kind_error(k, op))
    raise AssertionError("inalcanzable")


def _kind_error(kind: str, op: Operand) -> str:
    if kind == "r":
        return f"registro inválido: {op.text!r}"
    if kind == "m":
        return f"se esperaba desplazamiento(registro), p. ej. 8(sp): {op.text!r}"
    return f"se esperaba un inmediato o etiqueta: {op.text!r}"


class _Cursor:
    def __init__(self, tokens: list[Token], text: str):
        self.tokens, self.text, self.i, self.last_end = tokens, text, 0, 0

    def at(self, *kinds: str, offset: int = 0) -> bool:
        j = self.i + offset
        return j < len(self.tokens) and self.tokens[j].kind in kinds

    def done(self) -> bool:
        return self.i >= len(self.tokens)

    def next(self) -> Token:
        if self.done():
            raise LineError("la línea terminó antes de tiempo")
        token = self.tokens[self.i]
        self.i += 1
        self.last_end = token.end
        return token

    def expect(self, kind: str, message: str) -> Token:
        if not self.at(kind):
            found = self.tokens[self.i].text if not self.done() else "fin de línea"
            raise LineError(f"{message} (se encontró {found!r})")
        return self.next()

    def text_from(self, start: int) -> str:
        return self.text[start : self.last_end].strip()


def _operand(c: _Cursor) -> Operand:
    start = c.tokens[c.i].start
    if c.at("register") and c.at("+", "-", offset=1):
        raise LineError(f"no se esperaba un registro en una expresión: {c.tokens[c.i].text}")
    if c.at("register") and not c.at("(", offset=1):
        token = c.next()
        return Register(token.value, token.text)
    offset = Num(0) if c.at("(") else _expression(c)
    if c.at("("):
        c.next()
        reg = c.expect("register", "se esperaba un registro entre paréntesis")
        c.expect(")", "falta cerrar el paréntesis")
        return Memory(offset, Register(reg.value, reg.text), c.text_from(start))
    return Immediate(offset, c.text_from(start))


def _expression(c: _Cursor) -> Expr:
    expr = _term(c)
    while c.at("+", "-"):
        op = c.next().kind
        right = _term(c)
        expr = Add(expr, right if op == "+" else Neg(right))
    return expr


def _term(c: _Cursor) -> Expr:
    if c.done():
        raise LineError("falta un operando")
    token = c.next()
    match token.kind:
        case "number":
            return Num(token.value)
        case "ident":
            return Sym(token.text)
        case "-":
            return Neg(_term(c))
        case "+":
            return _term(c)
        case "reloc":
            c.expect("(", f"se esperaba '(' después de {token.text}")
            inner = _expression(c)
            c.expect(")", "falta cerrar el paréntesis")
            return Reloc(token.value, inner)
        case "register":
            raise LineError(f"no se esperaba un registro aquí: {token.text}")
        case _:
            raise LineError(f"no se esperaba {token.text!r}")
