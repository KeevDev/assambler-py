# Suma los elementos de un arreglo y guarda el resultado en `total`.
# Resultado esperado: total = 150 (0x96), también queda en a0.

        .equ N, 5

        .data
array:  .word 10, 20, 30, 40, 50
total:  .word 0

        .text
start:
        la   t0, array          # t0 = puntero al arreglo
        li   t1, N              # t1 = elementos restantes
        li   a0, 0              # a0 = acumulador
loop:
        lw   t2, 0(t0)
        add  a0, a0, t2
        addi t0, t0, 4
        addi t1, t1, -1
        bnez t1, loop

        la   t3, total
        sw   a0, 0(t3)
end:    j    end                # el procesador queda aquí al terminar
