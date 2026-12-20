# Single device, 2 MHz. A0 and B0 both on the pulled-up bus.
DRAIN 1
WAIT 1 0 4096
WAIT 1 1 2048
DRIVE 0 0 60
DRIVE 1 0 240
DRIVE 0 0 1
WAIT 1 1 16
COUNT 8
cmd: WAIT 1 0 2048
     IN 0 0 0 55
     WAIT 1 1 200
     NEXT cmd
BNE byte 0xcc reject
# ROM bytes 28 0a, LSB first.
LOAD 0x1450
COUNT 16
send0: WAIT 1 0 1024
       OUT 1 0 0 88
       DRIVE 0 0 1
       WAIT 1 1 20
       NEXT send0
# ROM bytes 31 92, LSB first.
LOAD 0x8c49
COUNT 16
send1: WAIT 1 0 1024
       OUT 1 0 0 88
       DRIVE 0 0 1
       WAIT 1 1 20
       NEXT send1
SIGNAL
MARK 0xaa
STOP
reject: MARK 0xee
STOP
