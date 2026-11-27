# Formato U: lui y auipc.

        lui   x1, 0x12345         # = 123450b7
        lui   x1, 0xFFFFF         # = fffff0b7
        lui   x1, 0               # = 000000b7
        auipc x1, 0x12345         # = 12345097
