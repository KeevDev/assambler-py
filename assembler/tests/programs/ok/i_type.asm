# Formato I: aritmética, desplazamientos, cargas, jalr y sistema.

        addi  x1, x2, 5           # = 00510093
        slti  x1, x2, 5           # = 00512093
        sltiu x1, x2, 5           # = 00513093
        xori  x1, x2, 5           # = 00514093
        ori   x1, x2, 5           # = 00516093
        andi  x1, x2, 5           # = 00517093
        addi  x1, x2, -2048       # = 80010093
        addi  x1, x2, 2047        # = 7ff10093
        slli  x1, x2, 31          # = 01f11093
        srli  x1, x2, 3           # = 00315093
        srai  x1, x2, 3           # = 40315093
        lb    x1, 8(x2)           # = 00810083
        lh    x1, 8(x2)           # = 00811083
        lw    x1, 8(x2)           # = 00812083
        lbu   x1, 8(x2)           # = 00814083
        lhu   x1, 8(x2)           # = 00815083
        lw    x1, -4(x2)          # = ffc12083
        jalr  x1, 8(x2)           # = 008100e7
        ecall                     # = 00000073
        ebreak                    # = 00100073
        fence                     # = 0ff0000f
