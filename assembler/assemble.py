import argparse
import sys
from pathlib import Path

from rv32i import AssemblyError, assemble
from rv32i import output

_FORMATS = {
    "hex": (".hex", output.to_hex),
    "bits": (".bits", output.to_bits),
    "raw": (".bin", bytes),
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Ensamblador RV32I")
    p.add_argument("source", type=Path, help="archivo .asm")
    p.add_argument("-o", "--output", type=Path, help="archivo de instrucciones (por defecto, el fuente con otra extensión)")
    p.add_argument("-f", "--format", choices=_FORMATS, default="hex", help="hex: $readmemh (por defecto) · bits: $readmemb · raw: bytes")
    p.add_argument("-l", "--listing", action="store_true", help="imprime dirección, palabra y fuente de cada instrucción")
    p.add_argument("--text-base", type=lambda x: int(x, 0), default=0, help="dirección de la primera instrucción (0)")
    p.add_argument("--data-base", type=lambda x: int(x, 0), default=0x2000, help="dirección de .data (0x2000)")
    args = p.parse_args(argv)

    if not args.source.is_file():
        print(f"no se encontró el archivo: {args.source}", file=sys.stderr)
        return 1
    try:
        program = assemble(args.source.read_text(), args.text_base, args.data_base)
    except AssemblyError as e:
        print(f"{args.source}: {len(e.errors)} error(es)", file=sys.stderr)
        for error in e.errors:
            print(error, file=sys.stderr)
        return 1

    extension, convert = _FORMATS[args.format]
    target = args.output or args.source.with_suffix(extension)
    _write(target, convert(program.text))
    print(f"{target}: {len(program.text) // 4} instrucciones")
    if program.data:
        data_target = target.with_name(f"{target.stem}_data{target.suffix}")
        _write(data_target, convert(program.data))
        print(f"{data_target}: {len(program.data)} bytes de datos desde {program.data_base:#x}")
    if args.listing:
        print()
        print(output.listing(program), end="")
    return 0


def _write(path: Path, content: str | bytes) -> None:
    if isinstance(content, str):
        path.write_text(content)
    else:
        path.write_bytes(content)


if __name__ == "__main__":
    sys.exit(main())
