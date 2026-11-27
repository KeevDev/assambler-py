from trace import build


class Session:
    def __init__(self):
        self.source = ""
        self.trace = None
        self.errors = []
        self.mode = "asm"
        self.pos = {"asm": 0, "run": 0}
        self.breakpoints: set[int] = set()

    def load(self, source: str) -> bool:
        self.source = source
        trace = build(source)
        self.errors = trace["errors"]
        self.trace = None if self.errors else trace
        self.pos = {"asm": 0, "run": 0}
        if self.trace:
            self.breakpoints = {n for n in map(self.snap, self.breakpoints) if n}
        return self.trace is not None

    @property
    def total(self) -> int:
        if not self.trace:
            return 0
        return len(self.trace["asm"]) - 1 if self.mode == "asm" else len(self.trace["run"]["steps"])

    @property
    def position(self) -> int:
        return self.pos[self.mode]

    def go(self, position: int) -> bool:
        position = max(0, min(self.total, position))
        changed = position != self.position
        self.pos[self.mode] = position
        return changed

    def asm_step(self) -> dict:
        return self.trace["asm"][self.pos["asm"]]

    def past(self, key: str) -> list[tuple]:
        steps = self.trace["asm"][: self.pos["asm"] + 1]
        return [(item, s is steps[-1]) for s in steps for item in s.get(key) or []]

    def addresses(self) -> dict[int, int]:
        steps = self.trace["asm"]
        if self.mode == "asm":
            steps = steps[: self.pos["asm"] + 1]
        return {s["addr"]["line"]: s["addr"]["addr"] for s in steps if s.get("addr")}

    def executed(self) -> dict | None:
        return self.trace["run"]["steps"][self.pos["run"] - 1] if self.pos["run"] else None

    def upcoming(self) -> dict | None:
        steps = self.trace["run"]["steps"]
        return steps[self.pos["run"]] if self.pos["run"] < len(steps) else None

    def machine(self) -> tuple[list[int], dict[int, int]]:
        run = self.trace["run"]
        regs = [0] * 32
        memory = {run["dataBase"] + i: b for i, b in enumerate(run["data"])}
        for s in run["steps"][: self.pos["run"]]:
            if s["reg"]:
                regs[s["reg"]["n"]] = s["reg"]["new"]
            if s["mem"] and s["mem"]["kind"] == "store":
                for k in range(s["mem"]["size"]):
                    memory[s["mem"]["addr"] + k] = s["mem"]["value"] >> 8 * k & 0xFF
        return regs, memory

    def memory_rows(self) -> list[int]:
        run = self.trace["run"]
        rows = set(range(run["dataBase"], run["dataBase"] + len(run["data"]), 4))
        rows |= {s["mem"]["addr"] & ~3 for s in run["steps"] if s["mem"]}
        return sorted(rows)

    def _first_addresses(self) -> dict[int, int]:
        first = {}
        for item in self.trace["run"]["listing"]:
            first.setdefault(item["line"], item["addr"])
        return first

    def snap(self, line: int) -> int | None:
        lines = self._first_addresses()
        return min((n for n in lines if n >= line), default=None)

    def toggle_breakpoint(self, line: int) -> None:
        line = self.snap(line) if self.trace else line
        if line:
            self.breakpoints ^= {line}

    def stops(self) -> list[int]:
        if self.mode == "asm":
            return [i for i, s in enumerate(self.trace["asm"]) if s["line"] in self.breakpoints]
        first = self._first_addresses()
        targets = {first[n] for n in self.breakpoints if n in first}
        return [i for i, s in enumerate(self.trace["run"]["steps"]) if s["pc"] in targets]

    def next_stop(self) -> int:
        return min((i for i in self.stops() if i > self.position), default=self.total)

    def previous_stop(self) -> int:
        return max((i for i in self.stops() if i < self.position), default=0)
