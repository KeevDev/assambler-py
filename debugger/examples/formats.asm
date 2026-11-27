# Una instrucción de cada formato: U, I, R, S, B y J.
# Resultado esperado: a2 = 12, también queda en value.

        .data
value:  .word 7

        .text
start:  la   t0, value          # formato U e I
        lw   a0, 0(t0)          # formato I (carga)
        li   a1, 5              # formato I
        add  a2, a0, a1         # formato R
        sw   a2, 0(t0)          # formato S
        bne  a2, a0, end        # formato B
        nop                     # no se ejecuta
end:    j    end                # formato J
