# Ensamblador RV32I con depurador visual

Ensamblador para RISC-V de 32 bits (conjunto base RV32I) escrito en Python, sin dependencias externas. Recibe un programa `.asm` y genera un archivo `.hex` con una instrucción de 32 bits por línea, listo para cargarse en un procesador en Verilog con `$readmemh`.

Lo que distingue a este proyecto es su **depurador visual**: una aplicación de escritorio que ejecuta el ensamblador real y permite recorrer, paso a paso y en ambos sentidos, todo lo que hizo para traducir el programa. En cada paso muestra qué etapa está trabajando, qué decisión tomó, cómo quedaron los bits de la instrucción y cuáles líneas de Python se ejecutaron. Después simula el programa sobre un modelo del procesador con su camino de datos.

![Depurador: codificación de un salto condicional](img/debugger-assemble.png)

## Contenido

```
assembler/     ensamblador (Python puro)
  assemble.py    programa de línea de comandos
  check.py       comprueba los programas de prueba
  rv32i/         el ensamblador, organizado por capas
  examples/      programas de ejemplo
  tests/         pruebas unitarias y programas de prueba
debugger/      depurador visual (PySide6)
  debug.py       abre la aplicación
  trace.py       ejecuta el ensamblador real y registra cada paso
  simulator.py   modelo de RV32I que ejecuta el programa
  session.py     posición, puntos de parada y estado de la máquina
  ui/            ventana, editor, vistas del ensamblador y camino de datos
```

## Requisitos

- Python 3.12 o superior.
- El ensamblador no necesita nada más.
- El depurador necesita PySide6: `pip install PySide6` (en Arch Linux: `sudo pacman -S pyside6`).

## Uso rápido

```bash
cd assembler
python assemble.py examples/sum.asm -l          # ensambla y muestra el listado
python ../debugger/debug.py examples/sum.asm    # abre el programa en el depurador
```

`assemble.py` genera `examples/sum.hex` (instrucciones) y, si el programa tiene sección `.data`, `examples/sum_data.hex` (memoria de datos inicial).

## El depurador

El depurador no reimplementa el ensamblador ni lo modifica: ejecuta el código real de `assembler/rv32i` bajo `sys.settrace` y registra cada etapa por la que pasa cada línea del programa. Por eso lo que se ve en pantalla es exactamente lo que hace el ensamblador, incluidas las líneas de Python que intervinieron. Tiene dos vistas.

### Vista Ensamblar

Recorre la traducción completa del programa, línea por línea y etapa por etapa:

| Etapa | Qué muestra |
|---|---|
| lexer | Cómo la línea se divide en tokens (registros, números, identificadores) |
| parser | La sentencia que resulta: etiquetas, mnemónico y operandos con su tipo |
| layout (pasada 1) | La dirección que recibe cada línea y cómo se llena la tabla de símbolos |
| pseudo | La traducción de cada pseudoinstrucción a instrucciones reales |
| encoder | El formato de la instrucción con cada campo de bits, su valor y la palabra hexadecimal resultante; en los saltos, el cálculo de la distancia |
| directives | Los bytes que genera cada directiva de datos |
| output | El contenido final del archivo `.hex` |

En cada paso se ven, además:

- **Qué está pasando**: una explicación del paso en lenguaje natural.
- **Código de Python que se ejecutó**: las funciones del ensamblador que intervinieron, con las líneas resaltadas.
- **Tabla de símbolos** y **memoria generada**, que se van llenando a medida que avanza el ensamblado.

### Vista Ejecutar

Simula el programa instrucción por instrucción sobre un modelo de RV32I:

- **Camino de datos animado** con las cinco etapas (buscar, decodificar, ejecutar, memoria, escribir), los valores que recorren cada conexión y la decisión de los saltos.
- **Registros**, con los que se leyeron en azul y los que cambiaron en amarillo, en decimal o hexadecimal.
- **Memoria de datos** con el nombre de cada variable.

La ejecución se detiene en un salto a sí mismo (el final habitual de un programa), en `ecall` o `ebreak`, ante un error o a los 3000 pasos.

![Depurador: ejecución de un salto en el camino de datos](img/debugger-run.png)

### Navegación

Se puede avanzar y retroceder libremente, saltar a cualquier punto con la barra de progreso, poner puntos de parada en el editor y reproducir de forma continua a distintas velocidades. El programa se puede editar dentro del depurador y volver a ensamblar sin cerrarlo.

| Tecla | Acción |
|---|---|
| `F10` / `Shift+F10` | Paso adelante / atrás |
| `F5` / `Shift+F5` | Ir al punto de parada siguiente / anterior |
| `F9` o clic en el margen | Poner o quitar un punto de parada |
| `F6` | Reproducir o pausar |
| `Ctrl+Enter` | Volver a ensamblar |
| `Ctrl+S` | Guardar |

## El ensamblador

- Las 40 instrucciones de usuario de RV32I.
- Pseudoinstrucciones: `nop li la mv not neg seqz snez sltz sgtz beqz bnez blez bgez bltz bgtz bgt ble bgtu bleu j jr ret call tail`.
- Directivas: `.text .data .word .half .byte .space .align .equ`.
- Registros por número (`x0`–`x31`) o por nombre ABI (`zero ra sp a0 t0 s0`…), etiquetas, expresiones (`array+8`) y `%hi`/`%lo`.
- Ensamblado en dos pasadas: la primera asigna direcciones y construye la tabla de símbolos; la segunda codifica, de modo que se pueden usar etiquetas definidas más abajo.
- Validación de rangos de cada inmediato según el tipo de instrucción.
- Reporta todos los errores del programa juntos, con su número de línea, y en ese caso no genera archivos.
- Salida en hexadecimal (`$readmemh`), binario en texto (`$readmemb`) o bytes.

El detalle de opciones, formatos de salida y arquitectura por capas está en [`assembler/README.md`](assembler/README.md).

### Arquitectura

| Capa | Módulo | Responsabilidad |
|---|---|---|
| base | `isa.py` | Registros, opcodes, funct3/funct7 y formatos de bits |
| 1 | `lexer.py` | Línea de texto → tokens |
| 2 | `parser.py`, `expressions.py` | Tokens → sentencia con operandos tipados |
| 3 | `pseudo.py`, `encoder.py`, `directives.py` | Pseudoinstrucciones, codificación y datos |
| 4 | `layout.py`, `assembler.py` | Primera y segunda pasada |
| 5 | `output.py` | Archivo `.hex` y listado |

Cada capa solo importa de su capa o de capas inferiores; la prueba `tests/test_layers.py` lo verifica.

## Pruebas

```bash
cd assembler
python -m unittest        # pruebas unitarias del ensamblador
python check.py           # programas que deben ensamblar y programas que deben fallar

cd ../debugger
python -m unittest        # pruebas del simulador y de la sesión
```
