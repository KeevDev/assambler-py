import inspect
import re
import sys
from pathlib import Path

import rv32i
from rv32i import AssemblyError, assemble, directives, encoder, isa, layout as layout_module, lexer, output, parser, pseudo
from rv32i.expressions import Add, Neg, Num, Reloc, Sym, evaluate, split_hi_lo
from rv32i.parser import Immediate, Memory, Register

from simulator import ABI, decode, disassemble, run, signed

PACKAGE = Path(rv32i.__file__).parent
SOURCES = {p.name: p.read_text().splitlines() for p in sorted(PACKAGE.glob("*.py"))}

FORMATS = {
    "R": [("funct7", 7, "f7"), ("rs2", 5, "rs2"), ("rs1", 5, "rs1"), ("funct3", 3, "f3"), ("rd", 5, "rd"), ("opcode", 7, "op")],
    "I": [("imm[11:0]", 12, "imm"), ("rs1", 5, "rs1"), ("funct3", 3, "f3"), ("rd", 5, "rd"), ("opcode", 7, "op")],
    "S": [("imm[11:5]", 7, "imm"), ("rs2", 5, "rs2"), ("rs1", 5, "rs1"), ("funct3", 3, "f3"), ("imm[4:0]", 5, "imm"), ("opcode", 7, "op")],
    "B": [("12", 1, "imm"), ("imm[10:5]", 6, "imm"), ("rs2", 5, "rs2"), ("rs1", 5, "rs1"), ("funct3", 3, "f3"), ("imm[4:1]", 4, "imm"), ("11", 1, "imm"), ("opcode", 7, "op")],
    "U": [("imm[31:12]", 20, "imm"), ("rd", 5, "rd"), ("opcode", 7, "op")],
    "J": [("20", 1, "imm"), ("imm[10:1]", 10, "imm"), ("11", 1, "imm"), ("imm[19:12]", 8, "imm"), ("rd", 5, "rd"), ("opcode", 7, "op")],
}
_SYMBOL = {"add": "+", "sub": "−", "xor": "^", "or": "|", "and": "&", "sll": "<<", "srl": ">>", "sra": ">>", "slt": "<", "sltu": "<"}
_COMPARE = {"beq": ("=", "≠"), "bne": ("≠", "="), "blt": ("<", "≥"), "bge": ("≥", "<"), "bltu": ("<", "≥"), "bgeu": ("≥", "<")}


def traced(fn, *args):
    hits: list[tuple] = []

    def local(frame, event, _):
        if event == "line":
            hits.append((frame.f_code, frame.f_lineno))
        return local

    def start(frame, event, arg):
        return local(frame, event, arg) if Path(frame.f_code.co_filename).parent == PACKAGE else None

    sys.settrace(start)
    try:
        result = fn(*args)
    finally:
        sys.settrace(None)
    return result, hits


def code_refs(hits, *names):
    refs = []
    for name in names:
        lines = [(code, n) for code, n in hits if code.co_name == name]
        if not lines:
            continue
        code = lines[0][0]
        source, first = inspect.getsourcelines(code)
        refs.append({"file": Path(code.co_filename).name, "fn": name, "start": first, "end": first + len(source) - 1, "hits": sorted({n for _, n in lines})})
    return refs


def expr_json(e):
    match e:
        case Num(value):
            return {"k": "Num", "v": value}
        case Sym(name):
            return {"k": "Sym", "v": name}
        case Neg(operand):
            return {"k": "Neg", "c": [expr_json(operand)]}
        case Add(left, right):
            return {"k": "Add", "c": [expr_json(left), expr_json(right)]}
        case Reloc(kind, operand):
            return {"k": f"%{kind}", "c": [expr_json(operand)]}


def operand_json(op):
    match op:
        case Register(number, text):
            return {"t": "Register", "text": text, "number": number}
        case Immediate(expr, text):
            return {"t": "Immediate", "text": text, "expr": expr_json(expr)}
        case Memory(offset, base, text):
            return {"t": "Memory", "text": text, "expr": expr_json(offset), "base": base.text, "number": base.number}


def instruction_text(m, ops):
    return f"{m} {', '.join(op.text for op in ops)}".strip()


def build(source: str) -> dict:
    lines = source.splitlines()
    result = {"lines": lines, "errors": []}
    try:
        program = assemble(source)
    except AssemblyError as e:
        for text in e.errors:
            m = re.match(r"línea (\d+): (.*)", text)
            result["errors"].append({"line": int(m[1]), "text": m[2]})
        return result
    result["asm"] = assembly_steps(lines, program)
    result["hex"] = output.to_hex(program.text)
    result["run"] = execution_steps(program)
    return result


def assembly_steps(lines, program):
    steps, statements = [], []

    for number, text in enumerate(lines, 1):
        tokens, hits = traced(lexer.tokenize, text)
        if not tokens:
            continue
        steps.append({
            "phase": "read", "module": "lexer", "line": number, "title": "Partir la línea en tokens",
            "text": f"El lexer reconoce {len(tokens)} {'pieza' if len(tokens) == 1 else 'piezas'}. Los espacios y comentarios se descartan.",
            "view": {"type": "tokens", "source": text, "tokens": [{"kind": t.kind, "text": t.text, "value": t.value, "start": t.start, "end": t.end} for t in tokens]},
            "code": code_refs(hits, "tokenize"),
        })
        st, hits = traced(parser.parse_line, number, text)
        statements.append(st)
        parts = []
        if st.labels:
            parts.append("etiqueta " + ", ".join(f"`{x}`" for x in st.labels))
        if st.mnemonic:
            parts.append(f"{'directiva' if st.mnemonic.startswith('.') else 'instrucción'} `{st.mnemonic}`")
        if st.operands:
            parts.append(f"{len(st.operands)} {'operando' if len(st.operands) == 1 else 'operandos'}")
        steps.append({
            "phase": "read", "module": "parser", "line": number, "title": "Entender la línea",
            "text": f"El parser arma una sentencia: {', '.join(parts)}.",
            "view": {"type": "statement", "labels": st.labels, "mnemonic": st.mnemonic, "operands": [operand_json(o) for o in st.operands]},
            "code": code_refs(hits, "parse_line", "_operand"),
        })

    bases = {"text": program.text_base, "data": program.data_base}
    source_lines, first = inspect.getsourcelines(layout_module.layout)
    loop_line = first + next(i for i, text in enumerate(source_lines) if text.strip().startswith("for st in"))
    previous, symbols, placements, section = {}, {}, [], "text"
    counter = {"text": 0, "data": 0}
    for k, st in enumerate(statements, 1):
        # layout real sobre las primeras k sentencias: así se ve cómo crece la tabla
        (symbols, placements), hits = traced(layout_module.layout, statements[:k], bases, [])
        starts = [i for i, (code, n) in enumerate(hits) if code.co_name == "layout" and n == loop_line]
        hits = hits[starts[-2]:] if len(starts) > 1 else hits
        added = [[name, value] for name, value in symbols.items() if name not in previous]
        previous = symbols
        placement = next((p for p in placements if p.statement is st), None)
        if st.mnemonic in directives.SECTIONS:
            section = directives.SECTIONS[st.mnemonic]
        before = counter[section]
        size = placement.size if placement else 0
        counter[section] += size
        address = bases[section] + before
        labels = [x for x in added if x[0] in st.labels]
        if st.mnemonic in directives.SECTIONS:
            text = f"Desde aquí todo va a la sección `{section}`, que empieza en `{bases[section]:#x}`."
        elif st.mnemonic in directives.SYMBOL_DEFINITIONS:
            text = f"Define la constante `{added[0][0]}` = {added[0][1]}. No ocupa memoria."
        else:
            text = "".join(f"La etiqueta `{n}` vale la dirección actual, `{v:#x}`. " for n, v in labels)
            if placement:
                how = ""
                if st.mnemonic in pseudo.PSEUDO and size != 4:
                    how = f" ({size // 4} instrucciones de 4 bytes)"
                text += f"`{st.mnemonic}` ocupa {size} bytes{how}: el contador pasa de {before} a {before + size}."
            else:
                text += "La línea solo tiene la etiqueta, así que no ocupa memoria."
        steps.append({
            "phase": "pass1", "module": "layout", "line": st.number, "title": "Pasada 1: calcular direcciones", "text": text,
            "view": {"type": "layout", "section": section, "base": bases[section], "before": before, "size": size, "mnemonic": st.mnemonic, "added": added},
            "symbols": added, "addr": {"line": st.number, "addr": address, "size": size} if placement else None,
            "code": code_refs(hits, "layout", "_size"),
        })

    for p in placements:
        st = p.statement
        pc = bases[p.section] + p.offset
        if st.mnemonic.startswith("."):
            content, hits = traced(directives.emit, st.mnemonic, st.operands, p.offset, p.section, symbols)
            steps.append({
                "phase": "pass2", "module": "directives", "line": st.number, "title": "Pasada 2: escribir los datos",
                "text": f"`{st.mnemonic}` escribe {len(content)} bytes desde `{pc:#x}`, en little-endian: el byte menos significativo va primero.",
                "view": {"type": "bytes", "addr": pc, "bytes": list(content), "unit": {".word": 4, ".half": 2}.get(st.mnemonic, 1), "operands": [o.text for o in st.operands], "name": st.mnemonic},
                "data": [{"addr": pc, "bytes": list(content), "line": st.number, "section": p.section}],
                "code": code_refs(hits, "emit"),
            })
            continue
        expansion = [(st.mnemonic, st.operands)]
        if st.mnemonic in pseudo.PSEUDO:
            expansion, hits = traced(pseudo.expand, st.mnemonic, st.operands, pc, symbols)
            steps.append({
                "phase": "pass2", "module": "pseudo", "line": st.number, "title": "Pasada 2: traducir la pseudoinstrucción",
                "text": f"`{st.mnemonic}` no existe en el procesador. Se cambia por {len(expansion)} {'instrucción real' if len(expansion) == 1 else 'instrucciones reales'}.",
                "view": {"type": "expand", "from": instruction_text(st.mnemonic, st.operands), "to": [instruction_text(m, o) for m, o in expansion], "calc": expand_calc(st, pc, symbols)},
                "code": code_refs(hits, "expand", "<lambda>", "_li", "split_hi_lo"),
            })
        for k, (m, ops) in enumerate(expansion):
            at = pc + 4 * k
            word, hits = traced(encoder.encode, m, ops, at, symbols)
            d = decode(word)
            fmt = d["fmt"]
            steps.append({
                "phase": "pass2", "module": "encoder", "line": st.number, "title": f"Pasada 2: codificar en formato {fmt}",
                "text": f"`{instruction_text(m, ops)}` queda en la dirección `{at:#x}` como la palabra `{word:08x}`.",
                "view": {"type": "encode", "fmt": fmt, "word": word, "addr": at, "asm": instruction_text(m, ops), "fields": fields(fmt, word, d), "calc": encode_calc(d, at, ops, symbols)},
                "words": [{"addr": at, "word": word, "line": st.number}],
                "code": code_refs(hits, "encode", f"{fmt.lower()}_type", "_pc_offset"),
            })

    hexa, hits = traced(output.to_hex, program.text)
    steps.append({
        "phase": "out", "module": "output", "line": None, "title": "Escribir el archivo .hex",
        "text": f"Cada palabra se escribe con 8 dígitos hexadecimales. Son {len(program.text) // 4} líneas, listas para `$readmemh`.",
        "view": {"type": "hex", "text": hexa, "data": output.to_hex(program.data) if program.data else ""},
        "code": code_refs(hits, "to_hex", "words"),
    })

    words = [(w["addr"], w["word"]) for s in steps for w in s.get("words", [])]
    assert words == [row[:2] for row in program.listing]
    return steps


def fields(fmt, word, d):
    bits, pos, out = f"{word:032b}", 0, []
    for name, width, cls in FORMATS[fmt]:
        value = bits[pos:pos + width]
        note = f"{ABI[int(value, 2)]} = x{int(value, 2)}" if name in ("rd", "rs1", "rs2") else {"opcode": "familia", "funct3": "operación", "funct7": "variante"}.get(name, "inmediato")
        out.append({"name": name, "width": width, "cls": cls, "bits": value, "note": note})
        pos += width
    return out


def encode_calc(d, pc, ops, symbols):
    if d["fmt"] in "BJ":
        target = pc + d["imm"]
        return [f"destino {ops[-1].text} = {target:#x}", f"distancia = {target:#x} − {pc:#x} = {d['imm']}", "el bit 0 no se guarda: siempre es 0"]
    if d["fmt"] == "S":
        return [f"desplazamiento = {d['imm']}, partido en dos campos", f"dato = {ABI[d['rs2']]}, base = {ABI[d['rs1']]}"]
    if d["fmt"] == "U":
        return [f"inmediato de 20 bits = {d['imm'] >> 12:#x}", f"en el registro vale {d['imm']:#x}"]
    if d["fmt"] == "I" and d["m"] not in ("ecall", "ebreak", "fence"):
        return [f"inmediato = {d['imm']}" + (f" → {d['imm'] & 0xFFF:#x} en complemento a dos" if d["imm"] < 0 else "")]
    if d["fmt"] == "R":
        return [f"{ABI[d['rd']]} = {ABI[d['rs1']]} y {ABI[d['rs2']]} operados con {d['m']}"]
    return []


def expand_calc(st, pc, symbols):
    if st.mnemonic == "la":
        target = evaluate(st.operands[1].expr, symbols)
        hi, lo = split_hi_lo(target - pc)
        return [f"distancia = {target:#x} − {pc:#x} = {target - pc:#x}", f"parte alta = {hi:#x}, parte baja = {lo}", f"{pc:#x} + {hi << 12:#x} + ({lo}) = {target:#x}"]
    if st.mnemonic == "li":
        value = signed(evaluate(st.operands[1].expr, symbols))
        if -2048 <= value <= 2047:
            return [f"{value} cabe en 12 bits con signo: basta un addi"]
        hi, lo = split_hi_lo(value)
        return [f"{value:#x} no cabe en 12 bits", f"parte alta = {hi:#x}, parte baja = {lo}"]
    return []


def execution_steps(program):
    steps, reason, _ = run(program)
    names = {v: n for n, v in program.symbols.items()}
    sources = {}
    number, text = None, ""
    for address, _, line, source in program.listing:
        if source:
            number, text = line, source
        sources[address] = (line, text if source else "")
    for s in steps:
        s["asm"] = disassemble(s["word"], s["pc"])
        s["line"] = sources[s["pc"]][0] if s["pc"] in sources else None
        s["text"] = explain(s, names)
    text_symbols = {n: v for n, v in program.symbols.items()}
    return {
        "steps": steps, "reason": reason, "symbols": text_symbols,
        "textBase": program.text_base, "dataBase": program.data_base, "data": list(program.data),
        "listing": [{"addr": a, "word": w, "line": n, "asm": disassemble(w, a), "src": re.split(r"#|//|;", src)[0].strip()} for a, w, n, src in program.listing],
    }


def show(value):
    n = signed(value)
    return str(n) if -4096 < n < 4096 else f"{value:#x}"


def explain(s, names):
    m = s["m"]
    rd, rs1, rs2 = ABI[s["rd"]], ABI[s["rs1"]], ABI[s["rs2"]]
    place = lambda a: f"`{a:#x}`" + (f" ({names[a]})" if a in names else "")
    if s["halt"] == "loop":
        return f"Salta a sí misma ({place(s['pc'])}): el programa terminó."
    if s["fmt"] == "R" or m in isa.ARITH_IMM or m in isa.SHIFT_IMM:
        base = m if s["fmt"] == "R" else {"slti": "slt", "sltiu": "sltu"}.get(m, m.removesuffix("i"))
        second, value = (rs2, show(s["b"])) if s["fmt"] == "R" else (str(s["imm"]), str(s["imm"]))
        if s["fmt"] != "R" and m == "addi" and s["rs1"] == 0:
            text = f"Pone {s['imm']} en `{rd}`."
        elif s["fmt"] != "R" and m == "addi" and s["imm"] == 0 and s["rd"]:
            text = f"Copia `{rs1}` ({show(s['a'])}) en `{rd}`." if rd != rs1 else f"Suma 0: `{rd}` sigue en **{show(s['result'])}**."
        else:
            op = _SYMBOL[base]
            if m == "addi" and s["imm"] < 0:
                op, second, value = "−", str(-s["imm"]), str(-s["imm"])
            text = f"`{rd} = {rs1} {op} {second}` = {show(s['a'])} {op} {value} = **{show(s['result'])}**."
        if s["rd"] == 0:
            text = "No cambia nada: el destino es `x0`, que siempre vale 0."
        return text
    if m in isa.LOADS:
        return f"Lee la memoria en `{rs1}` + {s['imm']} = {place(s['mem']['addr'])} y deja **{show(s['result'])}** en `{rd}`."
    if m in isa.STORES:
        return f"Guarda `{rs2}` (**{show(s['b'])}**) en la memoria, en `{rs1}` + {s['imm']} = {place(s['mem']['addr'])}."
    if m in isa.BRANCHES:
        yes, no = _COMPARE[m]
        cmp = f"`{rs1}` ({show(s['a'])}) {yes if s['taken'] else no} `{rs2}` ({show(s['b'])})"
        return f"{cmp}: se cumple, salta a {place(s['next'])}." if s["taken"] else f"{cmp}: no se cumple, sigue con la siguiente."
    if m in ("jal", "jalr"):
        where = f"Salta a {place(s['next'])}"
        return where + (f" y guarda el retorno `{s['result']:#x}` en `{rd}`." if s["rd"] else ". No guarda el retorno.")
    if m == "lui":
        return f"Pone `{s['result']:#x}` en `{rd}` (los 20 bits altos)."
    if m == "auipc":
        return f"`{rd}` = PC + {s['imm']:#x} = `{s['result']:#x}`."
    if m in ("ecall", "ebreak"):
        return f"`{m}`: el programa se detiene."
    return "Ordena los accesos a memoria. Aquí no cambia nada."
