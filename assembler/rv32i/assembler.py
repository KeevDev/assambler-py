from dataclasses import dataclass

from . import directives, encoder, pseudo
from .errors import AssemblyError, LineError, describe
from .layout import layout
from .parser import Operand, parse_line


@dataclass
class Program:
    text: bytearray
    data: bytearray
    text_base: int
    data_base: int
    symbols: dict[str, int]
    listing: list[tuple[int, int, int, str]]  # (dirección, palabra, línea, fuente)


def assemble(source: str, text_base: int = 0, data_base: int = 0x2000) -> Program:
    lines = source.splitlines()
    errors: list[tuple[int, Exception]] = []

    statements = []
    for number, text in enumerate(lines, 1):
        try:
            statement = parse_line(number, text)
        except LineError as e:
            errors.append((number, e))
            continue
        if statement is not None:
            statements.append(statement)

    bases = {"text": text_base, "data": data_base}
    symbols, placements = layout(statements, bases, errors)

    # Pasada 2: con todas las etiquetas conocidas, se codifica cada línea
    memory = {"text": bytearray(), "data": bytearray()}
    listing = []
    for p in placements:
        st, buf = p.statement, memory[p.section]
        pc = bases[p.section] + p.offset
        try:
            if st.mnemonic.startswith("."):
                buf += directives.emit(st.mnemonic, st.operands, p.offset, p.section, symbols)
            else:
                for k, word in enumerate(_instruction(st.mnemonic, st.operands, pc, symbols)):
                    buf += word.to_bytes(4, "little")
                    listing.append((pc + 4 * k, word, st.number, st.text.strip() if k == 0 else ""))
        except LineError as e:
            errors.append((st.number, e))
            del buf[p.offset :]
            buf += bytes(p.size)  # mantiene alineadas las direcciones de lo que sigue
        assert len(buf) == p.offset + p.size, f"línea {st.number}: tamaño distinto entre pasadas"

    if errors:
        errors.sort(key=lambda item: item[0])
        raise AssemblyError([describe(n, lines[n - 1], e) for n, e in errors])
    return Program(memory["text"], memory["data"], text_base, data_base, symbols, listing)


def _instruction(m: str, ops: list[Operand], pc: int, symbols: dict[str, int]) -> list[int]:
    if m in pseudo.PSEUDO:
        expansion = pseudo.expand(m, ops, pc, symbols)
        return [encoder.encode(bm, bops, pc + 4 * k, symbols) for k, (bm, bops) in enumerate(expansion)]
    return [encoder.encode(m, ops, pc, symbols)]
