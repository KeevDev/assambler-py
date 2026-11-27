# Depurador visual RV32I

Aplicación de escritorio que muestra, paso a paso, cómo el ensamblador traduce un programa y cómo lo ejecutaría el procesador. Se puede avanzar y retroceder. Usa el ensamblador de `../assembler` sin modificarlo.

Necesita Python 3.12 o más nuevo y PySide6 (`sudo pacman -S pyside6` o `pip install PySide6`).

```bash
python debug.py ../assembler/examples/sum.asm    # abre ese programa
python -m unittest                               # pruebas
```

| Vista | Qué muestra |
|---|---|
| Ensamblar | Lexer, parser, pasada 1, pseudoinstrucciones, codificación y salida, con las líneas de Python que se ejecutaron en cada paso |
| Ejecutar | Camino de datos animado, registros y memoria después de cada instrucción |

| Tecla | Acción |
|---|---|
| `F10` / `Shift+F10` | Paso adelante / atrás |
| `F5` / `Shift+F5` | Ir a la parada siguiente / anterior |
| `F9` o clic en el margen | Poner o quitar un punto de parada |
| `F6` | Reproducir o pausar |
| `Ctrl+Enter` | Volver a ensamblar |
| `Ctrl+S` | Guardar |

| Archivo | Qué hace |
|---|---|
| `debug.py` | Abre la aplicación |
| `session.py` | Posición, puntos de parada y estado de la máquina |
| `trace.py` | Corre el ensamblador real y registra cada paso |
| `simulator.py` | Ejecuta las 40 instrucciones de RV32I |
| `ui/` | Ventana, editor, vistas del ensamblador y camino de datos |

La ejecución se detiene en un salto a sí mismo, `ecall`, `ebreak`, un error o a los 3000 pasos.
