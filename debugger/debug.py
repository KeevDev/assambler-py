import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "assembler")]


def main() -> int:
    p = argparse.ArgumentParser(description="Depurador visual RV32I")
    p.add_argument("source", type=Path, help="archivo .asm")
    args = p.parse_args()
    if not args.source.is_file():
        print(f"no se encontró el archivo: {args.source}", file=sys.stderr)
        return 1
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("falta PySide6: sudo pacman -S pyside6  (o pip install PySide6)", file=sys.stderr)
        return 1
    from ui import theme
    from ui.window import Window

    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setFont(theme.font(10.5))
    app.setStyleSheet(theme.QSS)
    window = Window()
    window.load(args.source.resolve())
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
