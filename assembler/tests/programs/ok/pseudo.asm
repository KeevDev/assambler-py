# Pseudoinstrucciones: cada una y su traducción.

start:
        nop                       # = 00000013
        mv   a0, a1               # = 00058513
        not  a0, a1               # = fff5c513
        neg  a0, a1               # = 40b00533
        seqz a0, a1               # = 0015b513
        snez a0, a1               # = 00b03533
        sltz a0, a1               # = 0005a533
        sgtz a0, a1               # = 00b02533
        li   a0, -5               # = ffb00513
        li   a0, 0x12345678       # = 12345537 67850513
        li   a0, 0x12345FFF       # = 12346537 fff50513
        li   a0, 0x10000          # = 00010537
        beqz a0, start            # = fc0504e3
        bnez a0, start            # = fc0512e3
        blez a0, start            # = fca050e3
        bgez a0, start            # = fa055ee3
        bltz a0, start            # = fa054ce3
        bgtz a0, start            # = faa04ae3
        bgt  a0, a1, start        # = faa5c8e3
        ble  a0, a1, start        # = faa5d6e3
        bgtu a0, a1, start        # = faa5e4e3
        bleu a0, a1, start        # = faa5f2e3
        j    start                # = fa1ff06f
        jr   t0                   # = 00028067
        call start                # = f99ff0ef
        tail start                # = f95ff06f
        ret                       # = 00008067
