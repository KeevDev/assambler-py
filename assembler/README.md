# Ensamblador RV32I

Traduce ensamblador RISC-V (RV32I) a código máquina. Entra un archivo `.asm` y sale un `.hex` con una instrucción de 32 bits por línea, listo para cargarlo en el procesador.

## Requisitos

Solo Python 3.12 o más nuevo. No hay nada que instalar: no usa librerías externas.

```bash
python --version
```

## Guía rápida

### 1. Escribir el programa

Copia la plantilla y escribe tu código entre `start:` y `end:`:

```bash
cp examples/template.asm examples/mi_programa.asm
```

```asm
        .text
start:
        li   a0, 7
        li   a1, 5
        add  a2, a0, a1         # a2 = 12
end:    j    end                # el procesador se queda aquí al terminar
```

### 2. Ensamblar

Desde la carpeta `assembler/`:

```bash
python assemble.py examples/mi_programa.asm
```

```
examples/mi_programa.hex: 4 instrucciones
```

También funciona desde cualquier otra carpeta, dando la ruta del script: `python assembler/assemble.py ruta/al/programa.asm`.

### 3. Revisar la salida

`examples/mi_programa.hex` tiene una instrucción por línea, en hexadecimal:

```
00700513
00500593
00b50633
0000006f
```

Para ver qué instrucción es cada línea, agrega `-l` (listado):

```bash
python assemble.py examples/mi_programa.asm -l
```

```
dirección  palabra   línea  fuente
00000000   00700513      3  li   a0, 7
00000004   00500593      4  li   a1, 5
00000008   00b50633      5  add  a2, a0, a1         # a2 = 12
0000000c   0000006f      6  end:    j    end                # el procesador se queda aquí al terminar

símbolos:
  start            0x00000000
  end              0x0000000c
```

La primera columna es la dirección en memoria, la segunda la instrucción codificada (lo que va en el `.hex`) y la tercera la línea del `.asm` de donde salió.

### 4. Cargarlo en el procesador

```verilog
reg [31:0] instr_mem [0:1023];
initial $readmemh("mi_programa.hex", instr_mem);
```

Si el programa usa `.data`, también se genera `mi_programa_data.hex` con la memoria de datos, que empieza en `0x2000`.

## Opciones

| Opción | Qué hace | Por defecto |
|---|---|---|
| `-o archivo` | Nombre del archivo de salida | el fuente con extensión `.hex` |
| `-f hex` / `bits` / `raw` | Formato: hexadecimal (`$readmemh`), binario en texto (`$readmemb`) o bytes | `hex` |
| `-l` | Imprime el listado y la tabla de símbolos | apagado |
| `--text-base 0x...` | Dirección de la primera instrucción | `0x0` |
| `--data-base 0x...` | Dirección de inicio de `.data` | `0x2000` |
| `-h` | Muestra la ayuda | |

Ejemplos:

```bash
python assemble.py examples/sum.asm -o rom.hex          # salida con otro nombre
python assemble.py examples/sum.asm -f bits             # sum.bits, en 0 y 1
python assemble.py examples/sum.asm --data-base 0x1000  # datos desde 0x1000
```

## Cuando algo está mal

El ensamblador no se detiene en el primer error: los muestra todos, con su número de línea, y no escribe ningún archivo de salida.

```
bad.asm: 3 error(es)
línea 2: se esperaban 3 operandos y hay 2
    add  a0, a1
línea 3: desplazamiento de 12 bits fuera de rango: 99999 (debe estar entre -2048 y 2047)
    lw   t0, 99999(sp)
línea 4: símbolo no definido: nowhere
    j    nowhere
```

Termina con código 0 si todo salió bien y 1 si hubo errores, así que se puede usar en scripts.

## Pruebas

Correr después de cualquier cambio en el código:

```bash
python -m unittest           # resumen
python -m unittest -v        # una línea por prueba
python -m unittest tests.test_encoder    # solo un archivo
python -m unittest tests.test_encoder.BType    # solo un tipo de instrucción
```

### Programas que pasan y programas que fallan

```bash
python check.py                      # todos
python check.py ok                   # los que deben ensamblar
python check.py errors               # los que deben fallar
python check.py ruta/programa.asm    # uno solo
python check.py -q                   # solo lo que no pasa y el resumen
```

Están en `tests/programs/`. Lo que se espera va en un comentario de la misma línea:

```asm
        add  x3, x1, x2         # = 002081b3
        add  a0, a1             # error: se esperaban 3 operandos y hay 2
```

Un programa pasa si cada línea da lo que dice su comentario y no aparece ningún otro error. El código de salida es 0 si todo pasa y 1 si algo falla.

`test_encoder.py` tiene una clase por tipo de instrucción: `RType`, `ITypeArithmetic`, `ITypeShift`, `ITypeLoad`, `ITypeJalr`, `SType`, `BType`, `UType`, `JType` y `System`. Cada una prueba todas sus instrucciones, los límites del inmediato y los errores.

## Dónde se cambia cada cosa

| Quiero… | Archivo | Qué tocar |
|---|---|---|
| Agregar una pseudoinstrucción | `rv32i/pseudo.py` | Una entrada en `_ALIASES`: nombre, forma de los operandos (`"rri"` = registro, registro, inmediato) y su traducción |
| Agregar una instrucción de un formato existente | `rv32i/isa.py` | Agregarla a la tabla de su formato (`R_TYPE`, `ARITH_IMM`, `LOADS`…) con su funct3/funct7 |
| Agregar una directiva | `rv32i/directives.py` | Su tamaño en `size()` y sus bytes en `emit()` |
| Cambiar el mapa de memoria para siempre | `assemble.py` | Los valores por defecto de `--text-base` y `--data-base` |
| Cambiar el formato del `.hex` | `rv32i/output.py` | `to_hex()` |

Después de cualquier cambio, agrega una prueba en el archivo de `tests/` de esa capa y corre `python -m unittest`.

## Qué soporta

**Instrucciones RV32I (las 40 de usuario):** `lui auipc jal jalr beq bne blt bge bltu bgeu lb lh lw lbu lhu sb sh sw addi slti sltiu xori ori andi slli srli srai add sub sll slt sltu xor srl sra or and fence ecall ebreak`

**Pseudoinstrucciones:** `nop li la mv not neg seqz snez sltz sgtz beqz bnez blez bgez bltz bgtz bgt ble bgtu bleu j jal(1 op) jr jalr(1 op) ret call tail`

- `li` usa una instrucción (`addi`) si el valor cabe en 12 bits; si no, `lui` + `addi`.
- `la` siempre usa dos (`auipc` + `addi`), relativo al PC.
- `call` y `tail` se traducen a un solo `jal` (alcance de ±1 MiB, suficiente sin enlazador).

**Directivas:** `.text .data .word .half .byte .space/.zero .align .equ/.set` (`.globl` se ignora).

**Operandos:**
- Registros `x0`–`x31` o nombres ABI (`zero ra sp gp tp t0-t6 s0-s11 a0-a7 fp`).
- Números decimales, `0x`, `0b`, `'c'`, símbolos, sumas y restas (`array+8`), `%hi(...)` y `%lo(...)`.
- Memoria: `desplazamiento(registro)`, p. ej. `lw a0, 8(sp)` o `lw a0, %lo(var)(t0)`.
- El destino de los saltos es una **etiqueta o dirección**; el ensamblador calcula la distancia.
- Comentarios con `#`, `//` o `;`.

## Arquitectura por capas

El ensamblador está organizado como un traductor clásico. Cada capa recibe lo
que produce la anterior y **solo importa de su capa o de capas inferiores**
(lo verifica `tests/test_layers.py`).

Para ver el recorrido de una instrucción por cada capa, con el código que se ejecuta en cada paso, use el depurador visual (`../debugger`).

| Capa | Módulo | Entrada → salida | Pruebas |
|---|---|---|---|
| base | `isa.py` | registros, opcodes, funct3/funct7, formatos de bits | `test_encoder.py` |
| 1 | `lexer.py` | línea → `Token` (ident, register, number, reloc, puntuación) | `test_lexer.py` |
| 2 | `parser.py`, `expressions.py` | tokens → `Statement` con operandos tipados y expresiones en árbol | `test_parser.py` |
| 3 | `pseudo.py` | `li`, `la`, `mv`, `j`… → instrucciones base | `test_pseudo.py` |
| 3 | `encoder.py` | instrucción base + símbolos + pc → palabra | `test_encoder.py` |
| 3 | `directives.py` | directiva → tamaño (pasada 1) y bytes (pasada 2) | `test_assembler.py` |
| 4 | `layout.py` | sentencias → tabla de símbolos + ubicación de cada una | `test_assembler.py` |
| 4 | `assembler.py` | une todo → `Program` (memoria de texto, de datos, listado) | `test_assembler.py` |
| 5 | `output.py` | `Program` → texto para `$readmemh` / `$readmemb` | `test_assembler.py` |

**¿Por qué dos pasadas?** En `j end`, la etiqueta `end` puede estar más abajo.
La pasada 1 solo calcula cuántos bytes ocupa cada línea y así conoce la
dirección de todas las etiquetas; la pasada 2 ya puede codificar cualquier salto.

**Errores:** cada capa lanza `LineError`; el orquestador los acumula y al final
los reporta todos juntos, ordenados por línea, y el programa sale con código 1.

## Mapa de memoria por defecto

| Región | Dirección |
|---|---|
| Instrucciones (`.text`) | `0x0000` |
| Datos (`.data`) | `0x2000` |

Se cambia con `--text-base` y `--data-base` según cómo quede el procesador.
