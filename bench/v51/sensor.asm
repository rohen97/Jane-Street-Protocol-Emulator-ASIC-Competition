AUTO select
# A0 = CS, A1 = CLK, A2 = MOSI, A3 = MISO. 50 MHz chip, 1 MHz mode 0 SPI.
select: CAPTURE 0
        BEQ bit0 1 select
        WAIT 1 0 4096
        COUNT 8
input:  WAIT 3 2 4096
        CAPTURE 2
        WAIT 3 0 4096
        NEXT input

        BEQ byte 0xa5 fault
        BEQ byte 0x25 normal
        LOAD 0xffff           # Unrecognised request
        JUMP send
normal: LOAD 0x5560
        JUMP send
fault:  SIGNAL                # Ask B to mark this reply
        DRIVE 0 0 1           # Equalise path length
        LOAD 0x5561
send:   MARK 0xa1
        COUNT 15
output: OUT 8 0 3 1
        WAIT 3 2 4096
        WAIT 3 0 4096
        NEXT output
        OUT 8 0 3 1
        WAIT 3 2 4096
        WAIT 1 1 4096
        DRIVE 0 0 1
        MARK 0x11
        JUMP select
