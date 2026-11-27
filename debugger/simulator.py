from rv32i import isa

MASK = 0xFFFFFFFF
ABI = {number: name for name, number in isa.REGISTERS.items() if not name.startswith("x") and name != "fp"}

_OP = {codes: m for m, codes in isa.R_TYPE.items()}
_OP_IMM = {f3: m for m, f3 in isa.ARITH_IMM.items()}
_SHIFT = {codes: m for m, codes in isa.SHIFT_IMM.items()}
_LOAD = {f3: m for m, f3 in isa.LOADS.items()}
_STORE = {f3: m for m, f3 in isa.STORES.items()}
_BRANCH = {f3: m for m, f3 in isa.BRANCHES.items()}
_SIZES = {"lb": 1, "lbu": 1, "sb": 1, "lh": 2, "lhu": 2, "sh": 2, "lw": 4, "sw": 4}


class SimulationError(Exception):
    pass


def signed(value: int, bits: int = 32) -> int:
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> bits - 1 else value


def decode(word: int) -> dict:
    op = word & 0x7F
    f3, f7 = word >> 12 & 7, word >> 25
    d = {"rd": word >> 7 & 31, "rs1": word >> 15 & 31, "rs2": word >> 20 & 31}
    imm_i = signed(word >> 20, 12)
    if op == isa.OP and (f3, f7) in _OP:
        return d | {"fmt": "R", "m": _OP[f3, f7], "imm": 0}
    if op == isa.OP_IMM and f3 in _OP_IMM:
        return d | {"fmt": "I", "m": _OP_IMM[f3], "imm": imm_i}
    if op == isa.OP_IMM and (f3, f7) in _SHIFT:
        return d | {"fmt": "I", "m": _SHIFT[f3, f7], "imm": d["rs2"]}
    if op == isa.LOAD and f3 in _LOAD:
        return d | {"fmt": "I", "m": _LOAD[f3], "imm": imm_i}
    if op == isa.STORE and f3 in _STORE:
        return d | {"fmt": "S", "m": _STORE[f3], "imm": signed(f7 << 5 | d["rd"], 12)}
    if op == isa.BRANCH and f3 in _BRANCH:
        imm = (word >> 31) << 12 | (word >> 7 & 1) << 11 | (word >> 25 & 0x3F) << 5 | (word >> 8 & 0xF) << 1
        return d | {"fmt": "B", "m": _BRANCH[f3], "imm": signed(imm, 13)}
    if op == isa.JAL:
        imm = (word >> 31) << 20 | (word >> 12 & 0xFF) << 12 | (word >> 20 & 1) << 11 | (word >> 21 & 0x3FF) << 1
        return d | {"fmt": "J", "m": "jal", "imm": signed(imm, 21)}
    if op == isa.JALR and f3 == 0:
        return d | {"fmt": "I", "m": "jalr", "imm": imm_i}
    if op in (isa.LUI, isa.AUIPC):
        return d | {"fmt": "U", "m": "lui" if op == isa.LUI else "auipc", "imm": word & 0xFFFFF000}
    if op == isa.MISC_MEM and f3 == 0:
        return d | {"fmt": "I", "m": "fence", "imm": 0}
    if word in (isa.ECALL, isa.EBREAK):
        return d | {"fmt": "I", "m": "ecall" if word == isa.ECALL else "ebreak", "imm": 0}
    raise SimulationError(f"instrucción ilegal: {word:#010x}")


def disassemble(word: int, pc: int = 0) -> str:
    d = decode(word)
    m, imm = d["m"], d["imm"]
    rd, rs1, rs2 = (ABI[d[k]] for k in ("rd", "rs1", "rs2"))
    match d["fmt"]:
        case "R":
            return f"{m} {rd}, {rs1}, {rs2}"
        case "S":
            return f"{m} {rs2}, {imm}({rs1})"
        case "B":
            return f"{m} {rs1}, {rs2}, {pc + imm:#x}"
        case "U":
            return f"{m} {rd}, {imm >> 12:#x}"
        case "J":
            return f"{m} {rd}, {pc + imm:#x}"
    if m in isa.LOADS or m == "jalr":
        return f"{m} {rd}, {imm}({rs1})"
    if m in ("ecall", "ebreak", "fence"):
        return m
    return f"{m} {rd}, {rs1}, {imm}"


def _alu(m: str, a: int, b: int) -> int:
    match m.removesuffix("i") if m not in ("slti", "sltiu") else m.replace("i", ""):
        case "add":
            return a + b & MASK
        case "sub":
            return a - b & MASK
        case "sll":
            return a << (b & 31) & MASK
        case "srl":
            return a >> (b & 31)
        case "sra":
            return signed(a) >> (b & 31) & MASK
        case "slt":
            return int(signed(a) < signed(b))
        case "sltu":
            return int(a < b)
        case "xor":
            return a ^ b
        case "or":
            return a | b
        case "and":
            return a & b
    raise AssertionError(m)


_COMPARE = {
    "beq": lambda a, b: a == b,
    "bne": lambda a, b: a != b,
    "blt": lambda a, b: signed(a) < signed(b),
    "bge": lambda a, b: signed(a) >= signed(b),
    "bltu": lambda a, b: a < b,
    "bgeu": lambda a, b: a >= b,
}


class Machine:
    def __init__(self, program):
        self.regs = [0] * 32
        self.pc = program.text_base
        self.text_base, self.text_end = program.text_base, program.text_base + len(program.text)
        self.memory = {program.text_base + i: b for i, b in enumerate(program.text)}
        self.memory |= {program.data_base + i: b for i, b in enumerate(program.data)}

    def load(self, address: int, size: int) -> int:
        return int.from_bytes(bytes(self.memory.get(address + i & MASK, 0) for i in range(size)), "little")

    def step(self) -> dict:
        pc = self.pc
        if not self.text_base <= pc < self.text_end:
            raise SimulationError(f"el PC salió del programa: {pc:#x}")
        if pc % 4:
            raise SimulationError(f"el PC no es múltiplo de 4: {pc:#x}")
        word = self.load(pc, 4)
        d = decode(word)
        m, imm = d["m"], d["imm"]
        a, b = self.regs[d["rs1"]], self.regs[d["rs2"]]
        r = {"pc": pc, "word": word, **d, "a": a, "b": b, "alu": None, "result": None, "mem": None, "taken": None, "halt": None}
        target = pc + 4

        if d["fmt"] == "R":
            r["alu"] = r["result"] = _alu(m, a, b)
        elif m in isa.ARITH_IMM or m in isa.SHIFT_IMM:
            r["alu"] = r["result"] = _alu(m, a, imm & MASK)
        elif m in isa.LOADS:
            address, size = a + imm & MASK, _SIZES[m]
            value = self.load(address, size)
            r["alu"] = address
            r["result"] = value if m.endswith("u") else signed(value, 8 * size) & MASK
            r["mem"] = {"kind": "load", "addr": address, "size": size, "value": value}
        elif m in isa.STORES:
            address, size = a + imm & MASK, _SIZES[m]
            new = (b & (1 << 8 * size) - 1).to_bytes(size, "little")
            old = self.load(address, size)
            for i, byte in enumerate(new):
                self.memory[address + i & MASK] = byte
            r["alu"] = address
            r["mem"] = {"kind": "store", "addr": address, "size": size, "value": int.from_bytes(new, "little"), "old": old}
        elif m in isa.BRANCHES:
            r["alu"] = pc + imm & MASK
            r["taken"] = _COMPARE[m](a, b)
            if r["taken"]:
                target = r["alu"]
        elif m == "jal":
            r["alu"] = target = pc + imm & MASK
            r["result"] = pc + 4 & MASK
        elif m == "jalr":
            r["alu"] = target = a + imm & MASK & ~1
            r["result"] = pc + 4 & MASK
        elif m == "lui":
            r["alu"] = r["result"] = imm
        elif m == "auipc":
            r["alu"] = r["result"] = pc + imm & MASK
        elif m in ("ecall", "ebreak"):
            r["halt"] = m

        r["reg"] = None
        if r["result"] is not None and d["rd"]:
            r["reg"] = {"n": d["rd"], "old": self.regs[d["rd"]], "new": r["result"]}
            self.regs[d["rd"]] = r["result"]
        if target == pc:
            r["halt"] = "loop"
        r["next"] = target
        self.pc = target
        return r


def run(program, limit: int = 3000) -> tuple[list[dict], str, Machine]:
    machine, steps = Machine(program), []
    while len(steps) < limit:
        try:
            steps.append(machine.step())
        except SimulationError as e:
            return steps, str(e), machine
        if steps[-1]["halt"]:
            return steps, steps[-1]["halt"], machine
    return steps, f"se alcanzó el límite de {limit} pasos", machine
