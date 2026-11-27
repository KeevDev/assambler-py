# Datos: direcciones de cada etiqueta, con la y con %hi/%lo.

        .equ N, 3
        .data
a:      .byte 1, 2, N           # 0x2000
        .align 2
b:      .word 10, -1            # 0x2004
c:      .half 5                 # 0x200c
d:      .space 6                # 0x200e

        .text
        la   t0, a                # = 00002297 00028293
        la   t1, b                # = 00002317 ffc30313
        la   t2, d                # = 00002397 ffe38393
        lui  t3, %hi(c)           # = 00002e37
        lh   a0, %lo(c)(t3)       # = 00ce1503
        addi a1, x0, N+1          # = 00400593
