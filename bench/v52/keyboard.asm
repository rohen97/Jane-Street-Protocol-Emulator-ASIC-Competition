# Keyboard sends scan code 1C LSB first, with odd parity and released stop.
# Connect B0 to A0 and B1 to A1 through pulled-up open-drain lines.
DRAIN 3
LOAD 0x1c20
COUNT 11
bit: OUT 3 1 1 20
     UPDATE 1 0 2 40
     UPDATE 1 1 2 19
     NEXT bit
STOP
