import argparse
import re
import sys
from pathlib import Path

from rv32i import AssemblyError, assemble

PROGRAMS = Path(__file__).resolve().parent / "tests/programs"
_WORDS = re.compile(r"# = ((?:[0-9a-f]{8} ?)+)")
_ERROR = re.compile(r"# error: (.+)")


def check(path: Path) -> tuple[list[str], list[str]]:
    source = path.read_text()
    words, errors = {}, {}
    for number, text in enumerate(source.splitlines(), 1):
        if m := _WORDS.search(text):
            words[number] = m[1].split()
        if m := _ERROR.search(text):
            errors[number] = m[1].strip()

    try:
        program = assemble(source)
        actual, reported = {}, {}
        for _, word, number, _ in program.listing:
            actual.setdefault(number, []).append(f"{word:08x}")
    except AssemblyError as e:
        actual = {}
        found = [re.match(r"línea (\d+): (.*)", text) for text in e.errors]
        reported = {int(m[1]): m[2] for m in found}

    problems = []
    for number in sorted(errors | reported):
        if number not in reported:
            problems.append(f"línea {number}: se esperaba un error y no lo hubo")
        elif number not in errors:
            problems.append(f"línea {number}: error inesperado: {reported[number]}")
        elif errors[number] not in reported[number]:
            problems.append(f"línea {number}: se esperaba {errors[number]!r} y salió {reported[number]!r}")
    if not reported:
        for number, expected in words.items():
            if actual.get(number) != expected:
                problems.append(f"línea {number}: se esperaba {' '.join(expected)} y salió {' '.join(actual.get(number, []))}")

    if reported:
        details = [f"línea {n}: {text}" for n, text in sorted(reported.items())]
    else:
        details = [f"{sum(map(len, actual.values()))} instrucciones, {sum(map(len, words.values()))} comparadas"]
    return problems, details


def collect(targets: list[str]) -> list[Path]:
    paths = []
    for target in targets:
        path = PROGRAMS / target if target in ("ok", "errors") else Path(target)
        paths += sorted(path.rglob("*.asm")) if path.is_dir() else [path]
    return paths


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Comprueba programas .asm: los que deben ensamblar y los que deben fallar")
    p.add_argument("targets", nargs="*", default=["ok", "errors"], help="ok, errors, o archivos y carpetas (por defecto, ok y errors)")
    p.add_argument("-q", "--quiet", action="store_true", help="muestra solo lo que no pasa y el resumen")
    args = p.parse_args(argv)

    color = sys.stdout.isatty()
    paint = lambda code, text: f"\033[{code}m{text}\033[0m" if color else text
    failed, paths, group = 0, collect(args.targets), None
    for path in paths:
        if not path.is_file():
            print(f"no se encontró el archivo: {path}", file=sys.stderr)
            return 1
        problems, details = check(path)
        failed += bool(problems)
        if args.quiet and not problems:
            continue
        if path.parent != group:
            group = path.parent
            print(f"\n{group.name}/")
        print(f"  {paint(31, 'FALLA') if problems else paint(32, 'PASA ')}  {path.name}")
        for line in problems or details:
            print(paint(31 if problems else 90, f"         {line}"))
    print(f"\n{len(paths) - failed} de {len(paths)} pasan")
    return 1 if failed or not paths else 0


if __name__ == "__main__":
    sys.exit(main())
