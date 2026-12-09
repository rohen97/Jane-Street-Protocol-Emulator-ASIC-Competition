# 8N1 frame for 0xA6, least significant bit first; eight clocks per bit.
LOW 8   # start
LOW 8   # bit 0
HIGH 8
HIGH 8
LOW 8
LOW 8
HIGH 8
LOW 8
HIGH 8  # bit 7
HIGH 8  # stop
HALT
