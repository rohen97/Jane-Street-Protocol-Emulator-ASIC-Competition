# Demodulated active-low IR on A0, 200 kHz. A=repeat, B=data.
WAIT 1 0 4096
WAIT 1 1 2400
DRIVE 0 0 500
CAPTURE 0
BEQ bit0 0 repeat
WAIT 1 0 400
FRAMES 4
byte: COUNT 8
bit: WAIT 1 1 200
     DRIVE 0 0 197
     CAPTURE 0
     WAIT 1 0 200
     NEXT bit
MARK 0x0b
ADVANCE byte
STOP
repeat: MARK 0x0a
STOP
