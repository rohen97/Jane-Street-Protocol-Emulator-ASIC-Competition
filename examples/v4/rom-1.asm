# Single device, 2 MHz. A0 and B0 both on the pulled-up bus.
DRAIN 1
AWAIT 65536
# ROM bytes 76 11, LSB first.
LOAD 0x6e88
COUNT 16
send0: WAIT 1 0 1024
       OUT 1 0 0 88
       DRIVE 0 0 1
       WAIT 1 1 20
       NEXT send0
# ROM bytes 05 57, LSB first.
LOAD 0xa0ea
COUNT 16
send1: WAIT 1 0 1024
       OUT 1 0 0 88
       DRIVE 0 0 1
       WAIT 1 1 20
       NEXT send1
MARK 0xbb
STOP
