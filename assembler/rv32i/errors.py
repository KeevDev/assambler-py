class LineError(Exception):
    pass


class AssemblyError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def describe(number: int, text: str, error: Exception) -> str:
    return f"línea {number}: {error}\n    {text.strip()}"
