# Device to host, 1 MHz engine A. A0 clock, A1 data. Sample on falling edges.
# The branch address holds parity so the nine shifted bits remain intact.
        WAIT 1 0 4096
        CAPTURE 1
        BEQ bit0 1 bad
        WAIT 1 1 4096
        COUNT 9
even:   WAIT 1 0 4096
        CAPTURE 1
        WAIT 1 1 4096
        BEQ bit0 1 toOdd
        NEXT even
        JUMP bad
toOdd:  NEXT odd
        JUMP checkStop
odd:    WAIT 1 0 4096
        CAPTURE 1
        WAIT 1 1 4096
        BEQ bit0 1 toEven
        NEXT odd
        JUMP checkStop
toEven: NEXT even
        JUMP bad
checkStop: WAIT 1 0 4096
        CAPTURE 1
        BEQ bit0 0 bad
        MARK 0x51
        STOP
bad:    MARK 0xee
        STOP
