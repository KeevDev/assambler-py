# Formato S: los tres almacenamientos y el inmediato partido.

        sb  x1, 8(x2)             # = 00110423
        sh  x1, 8(x2)             # = 00111423
        sw  x1, 8(x2)             # = 00112423
        sw  x1, -2048(x2)         # = 80112023
        sw  x1, 2047(x2)          # = 7e112fa3
