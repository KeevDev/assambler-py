# Muestra todos los errores juntos y ordenados por línea.

start:  li   a0, 5
        add  a0, a1             # error: se esperaban 3 operandos y hay 2
        lw   t0, 99999(sp)      # error: fuera de rango
        foo  a0                 # error: instrucción desconocida: foo
        addi a0, a0, 1
        j    nowhere            # error: símbolo no definido
