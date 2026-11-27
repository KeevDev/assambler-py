# Plantilla para un programa nuevo.
# Copiar:     cp examples/template.asm examples/mi_programa.asm
# Ensamblar:  python assemble.py examples/mi_programa.asm -l

        .data                   # opcional: borrar si no se usan datos
value:  .word 0

        .text
start:
        # tu código aquí

end:    j    end                # el procesador se queda aquí al terminar
