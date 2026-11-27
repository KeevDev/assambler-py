import ast
import unittest
from pathlib import Path

LAYERS = {
    "isa": 0, "errors": 0,
    "lexer": 1,
    "expressions": 2, "parser": 2,
    "pseudo": 3, "encoder": 3, "directives": 3,
    "layout": 4, "assembler": 4,
    "output": 5,
}

PACKAGE = Path(__file__).resolve().parent.parent / "rv32i"


def internal_imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.level == 1:
            if node.module:
                names.add(node.module.split(".")[0])
            else:  # from . import isa, pseudo
                names.update(alias.name for alias in node.names)
    return names


class Layers(unittest.TestCase):
    def test_every_module_has_a_layer(self):
        modules = {p.stem for p in PACKAGE.glob("*.py")} - {"__init__"}
        self.assertEqual(modules, set(LAYERS))

    def test_no_upward_imports(self):
        for module, layer in LAYERS.items():
            for imported in internal_imports(PACKAGE / f"{module}.py"):
                with self.subTest(module=module, imported=imported):
                    self.assertLessEqual(LAYERS[imported], layer, f"{module} (capa {layer}) importa {imported}")


if __name__ == "__main__":
    unittest.main()
