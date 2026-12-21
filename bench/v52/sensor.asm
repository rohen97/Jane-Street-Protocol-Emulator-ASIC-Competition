# Freeze after six events following the first cut, timeout or requested fault.
WINDOW 6
AUTO select
# A0 = CS, A1 = CLK, A2 = MOSI, A3 = MISO. 50 MHz chip, 1 MHz mode 0 SPI.
select: CAPTURE 0
        BEQ bit0 1 select
        # A selection alone is not a question. The guarded clock wait
        # cancels on CS high even before AUTO has entered a frame.
        WAIT 3 2 4096
        WAIT 1 0 4096
        MARK 0xa1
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
        TRIP 0xf1             # Keep command and timestamp without extra delay
        LOAD 0x5561
send:   COUNT 15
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
