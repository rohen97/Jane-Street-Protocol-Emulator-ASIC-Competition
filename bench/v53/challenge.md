# A sealed exercise for the frozen chip

I wrote this exercise after freezing V5.2. For a blind replication give a participant only this spec, the assembler and ISA, with no access to my solution. Record instruction count, failures and any changes required. I have not run an independent human trial.

A counter sends 1–8 data bits, most significant first. Each symbol lasts 40 chip ticks. A0 rises for 20 then falls for 20. A1 carries data and A2 is high only on the final symbol. Both are stable throughout each symbol. At 50 MHz, drive A3 with the XOR of all data bits 15 ticks into the final high phase. Otherwise leave it released at the sample. Release it by tick 15 of the low phase. Accept the next message without host help. Ignore idle intervals shorter than 1,000 clocks. Senders own A0–A2 throughout. No reset between messages.

Test every legal bit string. Include two identical messages in succession and change one bit to force a different output. Measure behaviour if a sender stops. No promise for malformed framing or a perpetual idle.
