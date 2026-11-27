import re
from dataclasses import dataclass

from . import isa
from .errors import LineError


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    value: int | str | None  # número, nº de registro o "hi"/"lo"
    start: int
    end: int


_PATTERN = re.compile(
    r"""
      (?P<space>\s+)
    | (?P<comment>(?:\#|//|;).*)
    | (?P<number>0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)
    | (?P<char>'(?:\\.|[^'\\])')
    | (?P<reloc>%(?:hi|lo)\b)
    | (?P<ident>[A-Za-z_.$][\w.$]*)
    | (?P<punct>[,:()+\-])
    """,
    re.VERBOSE,
)

_ESCAPES = {"n": 10, "t": 9, "r": 13, "0": 0, "\\": 92, "'": 39}


def tokenize(text: str) -> list[Token]:
    tokens = []
    pos = 0
    while pos < len(text):
        m = _PATTERN.match(text, pos)
        if not m:
            raise LineError(f"carácter inesperado: {text[pos]!r}")
        if m.lastgroup == "comment":
            break
        if m.lastgroup != "space":
            tokens.append(_token(m.lastgroup, m.group(), pos, m.end()))
        pos = m.end()
    return tokens


def _token(group: str, lexeme: str, start: int, end: int) -> Token:
    match group:
        case "number":
            value = int(lexeme, 0) if lexeme[:2].lower() in ("0x", "0b") else int(lexeme)
            return Token("number", lexeme, value, start, end)
        case "char":
            body = lexeme[1:-1]
            if len(body) == 1:
                return Token("number", lexeme, ord(body), start, end)
            if body[1] not in _ESCAPES:
                raise LineError(f"secuencia de escape desconocida: {lexeme}")
            return Token("number", lexeme, _ESCAPES[body[1]], start, end)
        case "reloc":
            return Token("reloc", lexeme, lexeme[1:], start, end)
        case "ident" if lexeme.lower() in isa.REGISTERS:
            return Token("register", lexeme, isa.REGISTERS[lexeme.lower()], start, end)
        case "ident":
            return Token("ident", lexeme, lexeme, start, end)
        case _:
            return Token(lexeme, lexeme, None, start, end)
