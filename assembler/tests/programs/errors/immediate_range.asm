# El inmediato de 12 bits va de -2048 a 2047.

        addi a0, a0, 2047
        addi a0, a0, 2048       # error: inmediato de 12 bits fuera de rango
        addi a0, a0, -2049      # error: inmediato de 12 bits fuera de rango
