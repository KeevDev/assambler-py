# Formato J: jal con y sin registro.

start:
        jal  x1, end              # = 010000ef
        jal  end                  # = 00c000ef
        jal  x0, start            # = ff9ff06f
        nop                       # = 00000013
end:
        jal  x0, end              # = 0000006f
