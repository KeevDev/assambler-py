# lw y sw necesitan desplazamiento(registro).

        lw   a0, a1             # error: se esperaba desplazamiento(registro)
        sw   a0, 4(sp           # error: falta cerrar el paréntesis
        lw   a0, 4096(sp)       # error: desplazamiento de 12 bits fuera de rango
