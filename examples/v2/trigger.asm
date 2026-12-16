# B0 is pulled low externally when released.
listen: AWAIT 1048576
        DRIVE 0 0 1
        MARK 0xb1
        DRIVE 0 0 1
        DRIVE 1 1 4         # High for 80 ns at 50 MHz
        DRIVE 0 0 1
        JUMP listen
