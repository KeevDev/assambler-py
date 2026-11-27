# Un salto condicional llega hasta 4 KiB.

        beq  a0, a1, far        # error: distancia del salto fuera de rango
        .space 4096
far:    nop
