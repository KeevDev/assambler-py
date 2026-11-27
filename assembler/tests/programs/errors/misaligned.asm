# Después de un .byte la dirección no es múltiplo de 4.

        .byte 1
        nop                     # error: no es múltiplo de 4
