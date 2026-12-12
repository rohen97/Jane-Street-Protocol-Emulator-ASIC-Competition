# 25 MHz only. Start once with 0x30. The timeout edge already releases CSn.
HIGH 12       # 12 drive cycles plus the release cycle give 520 ns high
LOW 1
WAIT_HIGH 5
HALT
