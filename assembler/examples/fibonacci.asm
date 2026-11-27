# Calcula fib(10) con una subrutina y la pila.
# Resultado esperado: a0 = 55 (0x37).

.data
n:          .word 10        # entrada: calcula fib(n)
result:     .word 0
fib_values: .space 44       # 11 enteros de 32 bits (fib(0) a fib(10))

.text
start:
        li   sp, 0x3000
        la   t2, n
        lw   a0, 0(t2)       # a0 = n
        call fib

        la   t2, result
        sw   a0, 0(t2)       # Guarda el resultado final

end:
        j    end

# fib(n) iterativo: a0 = n -> a0 = fib(n)
fib:
        addi sp, sp, -8
        sw   ra, 4(sp)
        sw   s0, 0(sp)

        li   t0, 0          # fib(i)
        li   t1, 1          # fib(i+1)

        la   t2, fib_values
        sw   t0, 0(t2)      # fib(0)
        sw   t1, 4(t2)      # fib(1)

        beqz a0, done

        li   t3, 1          # Índice de Fibonacci

step:
        add  s0, t0, t1
        mv   t0, t1
        mv   t1, s0

        slli t4, t3, 2      # Índice * 4 (bytes)
        add  t5, t2, t4
        sw   t0, 0(t5)      # Guarda fib(t3)

        addi t3, t3, 1
        addi a0, a0, -1
        bnez a0, step

done:
        mv   a0, t0

        lw   s0, 0(sp)
        lw   ra, 4(sp)
        addi sp, sp, 8
        ret