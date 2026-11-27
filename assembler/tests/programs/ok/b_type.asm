# Formato B: los seis saltos, hacia atrás y hacia adelante.

start:
        beq  x1, x2, start        # = 00208063
        bne  x1, x2, start        # = fe209ee3
        blt  x1, x2, start        # = fe20cce3
        bge  x1, x2, start        # = fe20dae3
        bltu x1, x2, start        # = fe20e8e3
        bgeu x1, x2, start        # = fe20f6e3
        beq  x1, x2, end          # = 00208463
        nop                       # = 00000013
end:
        bne  x1, x2, end          # = 00209063
