from .assembler import Program


def words(memory: bytes) -> list[int]:
    data = bytes(memory) + bytes(-len(memory) % 4)
    return [int.from_bytes(data[i : i + 4], "little") for i in range(0, len(data), 4)]


def to_hex(memory: bytes) -> str:
    return "".join(f"{w:08x}\n" for w in words(memory))


def to_bits(memory: bytes) -> str:
    return "".join(f"{w:032b}\n" for w in words(memory))


def listing(program: Program) -> str:
    rows = ["dirección  palabra   línea  fuente"]
    for address, word, number, source in program.listing:
        rows.append(f"{address:08x}   {word:08x}  {number:5}  {source}" if source else f"{address:08x}   {word:08x}")
    if program.symbols:
        rows += ["", "símbolos:"]
        rows += [f"  {name:<16} {value:#010x}" for name, value in sorted(program.symbols.items(), key=lambda kv: kv[1])]
    return "\n".join(rows) + "\n"
