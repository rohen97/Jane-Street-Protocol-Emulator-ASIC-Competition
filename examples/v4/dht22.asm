# A0, 1 MHz. Pull down for 1.2 ms. Detect response and capture 5 bytes.
DRAIN 1
DRIVE 1 0 1200
DRIVE 0 0 1
WAIT 1 1 10
WAIT 1 0 100
WAIT 1 1 120
WAIT 1 0 120
FRAMES 5
byte: COUNT 8
bit: WAIT 1 1 90
     DRIVE 0 0 37
     CAPTURE 0
     WAIT 1 0 80
     NEXT bit
MARK 0xd0
ADVANCE byte
STOP
