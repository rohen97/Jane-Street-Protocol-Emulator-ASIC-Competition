# 1-Wire reset and presence sample at 5 MHz. External pull-up on A0.
DRAIN 1
DRIVE 1 0 2400
DRIVE 0 0 351
CAPTURE 0
MARK 0x11
DRIVE 0 0 2049
WAIT 1 1 1
MARK 0x12
STOP
