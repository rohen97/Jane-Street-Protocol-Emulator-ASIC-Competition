# How I made two programmable ports share one I²C bus

[Competition write-up](../README.md) · [Program generator](../tools/v2_i2c.py) · [Pin tests](../test/v2_i2c.py) · [RTL measurements](verification/v2/i2c.csv)

A temperature sensor can take two requests to answer one question. First I tell it which register I want. Then I switch direction and read its value. Between those requests I must keep control of the bus. If the sensor refuses the register number, I must stop before I ask for the value.

I used this exchange to test three things that matter to a protocol emulator. Can my chip let another device control the wires? Can it decide what to do from the answer? Can one program pass work to another without a host in the middle?

## Start with two wires

The clock is SCL and the data line is SDA. Each has a pull-up. A device sends a zero by pulling a line low. It sends a one by letting go. If either end still pulls low, both ends see zero. I added a programmable open-drain setting so this rule applies to every output instruction on the selected pins.

A falling SDA while SCL is high starts a message. With SCL low I can change data. The receiver reads it when SCL is high. Eight bits make a byte. On the ninth clock the sender releases SDA and the receiver can pull it low to acknowledge (ACK). Leaving it high means NACK. Raising SDA while SCL is high ends the exchange (STOP). I followed [NXP UM10204, section 3.1](https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/other/18306/1/UM10204_I2CSpec.pdf?inline=true#page=8).

## Follow a register read

I tested an example sensor at seven-bit address `0x52`. The eighth bit selects write or read, so the two address bytes on the wire are `0xA4` and `0xA5`.

| Step | What I observed on the bus | What the chip does next |
| --- | --- | --- |
| 1 | START, `A4`, ACK | Lane A sends the register number. |
| 2 | `37`, ACK | A releases SDA while SCL is low. It releases SCL, checks both wires are high and signals B. |
| 3 | Repeated START, `A5`, ACK | B takes over without an intervening STOP and listens for data. |
| 4 | `8D`, NACK, STOP | B leaves SDA high on the ninth clock because it wants only one byte. |

The same high ninth bit has two meanings here. A sensor that refuses `37` makes the read unsafe. A controller that refuses more data after `8D` has finished normally. My programs distinguish those cases using the stage of the exchange.

A one-byte read fills all 32 instruction slots. I reused that read program in lane B by changing its first wait. It now waits for a signal from A. On a rejected pointer, A sends STOP and withholds that signal. B releases its pins throughout the wait and records a timeout at tick 20,000 (400 µs). This is a deliberate limit on the whole first phase, including any clock stretching.

| Program | Words in A | Words in B |
| --- | ---: | ---: |
| Write one byte | 27 | 0 |
| Read one byte | 32 | 0 |
| Act as a target for a single read or write | 32 | 0 |
| Write a register number and read one byte | 32 | 32 |

The target compares the seven address bits before it acknowledges. A mismatch leaves the bus alone. A match lets the last bit choose between receiving the next byte and sending a preloaded reply. I can therefore use the same program to exercise a controller in either direction.

## What the timing tests changed

At 50 MHz, each chip clock lasts 20 ns. For a nominal 400 kHz bus I get 125 clocks per bit. A half-and-half split would give only 1.25 µs low. The [Fast-mode minimum is 1.3 µs](https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/other/18306/1/UM10204_I2CSpec.pdf?inline=true#page=44), so I gave more time to the low phase.

A slow target may hold SCL low after I release it. I wait until I see SCL high before counting the rest of the high phase. In an early test, an independent target released SCL between chip edges. I measured just 499 clocks between rising edges at 100 kHz. My first fix added a guard clock during ACK. Then I moved the delay to the middle of a data byte and found the same gap. At 400 kHz I saw 124 clocks instead of 125.

I changed both the transmit and receive programs to include one extra clock on every data bit. I also allow for the counter setup instruction that a rejected read skips. The table shows my controller's **unstretched data clock** after the change. Dividing 50 MHz by the period gives the sustained bit rate. START, ACK, STOP and any waiting reduce useful throughput further.

| Nominal rate | Low + high in chip clocks | Period | Sustained rate | Reduction |
| --- | ---: | ---: | ---: | ---: |
| 100 kHz | 250 + 251 | 501 clocks | 99.8004 kHz | 0.20% |
| 400 kHz | 70 + 56 | 126 clocks | 396.8254 kHz | 0.79% |

The independent controller still drives my target at exactly 100 and 400 kHz. After a peer releases SCL between chip clocks, the sampled high phase may be one tick shorter. The guard keeps successive rising edges at least 500 or 125 clocks apart in the tests.

I checked [34 RTL cases](verification/v2/i2c.csv), half at each speed. I paired both engines, then tested each against a [separate Verilog peer](../test/v2_i2c.v). My decoder reconstructs messages from the wires and checks the event logs separately. It also checks data setup, clock widths, START and STOP timing, and that neither lane drives a high.

- With a 350-clock low interval on address ACK, the external target still returned `BC` correctly at both rates.
- I moved that stretch to the low phase after clock 15 for a read and a write. On the read, the target changed SDA just 13 clocks (260 ns) before raising SCL at 100 kHz, or five clocks (100 ns) at 400 kHz. Those are the smallest whole-clock setup times allowed at 50 MHz. Both directions transferred `93` correctly.
- With a 5,000-clock hold, the controller exhausted its 4,096-clock wait (81.92 µs), recorded tag `FE` and released both wires. It cannot force a STOP while another device holds SCL low.
- A wrong address drew no ACK from my target. A rejected address or data byte ended the controller's transfer with STOP. The rejected register number produced no read request.

**Can one clock change the outcome?** I had the peer release SCL just in time for the final synchronized sample, then delayed it by 20 ns. At both rates the first read returned `AB`. The second recorded a timeout without a data event. I counted from the start of the low phase, added the 4,096-clock wait and subtracted two clocks for the input synchronizer. The exact boundary below applies to the simulated peer's clock phase.

| Nominal rate | Last successful low interval | First late interval |
| --- | ---: | ---: |
| 100 kHz | 4,344 clocks | 4,345 clocks |
| 400 kHz | 4,164 clocks | 4,165 clocks |

I also ran 40 separate RTL cases, moving a 350-clock stretch along the message. I tested each position after edges 9 through 18, at both speeds, in both directions. Alternating the data bits in `0xAA` forces successive changes. On reads I left 13 or five chip clocks of setup time before the data or final NACK was sampled. The last stretch delays STOP. This follows the same test fixture through different parts of the message.

## Reproduce the experiment

From the repository root with Python 3.10+ and Icarus Verilog, run

```sh
python3 -B test/v2_i2c.py --csv i2c.csv
python3 -B test/v2_i2c.py --stretch-sweep
python3 -B tools/v2_i2c.py pointer 0x52 0x37 --khz 400 > lane-a.hex
python3 -B tools/v2_i2c.py triggered-read 0x52 --khz 400 > lane-b.hex
python3 -B tools/v2_i2c.py target 0x52 0x8d --stretch 320 > target.hex
```

Each line of a hex file is one 24-bit word for the [host loader](info.md). For the register read, load A and B and start them together. Connect `uio[0]` and `uio[4]` to SDA, and `uio[1]` and `uio[5]` to SCL. Both lanes must use open drain. The register read needs an external target. For a separate single-byte test, pair `write 0x52 0x37` or `read 0x52` in A with `target.hex` in B.

Tag `21` records an ACK sample in bit zero. Tag `22` records the received byte in bits 8 through 1, with the final NACK in bit zero. Tag `23` records target completion with the address byte for a read, or the address byte followed by data for a write.

In the CSV, `kHz` selects the nominal mode. `nack_at` is zero for no injected rejection, one for address and two for data. `stretch_after_edge` counts rising edges before the extended low phase. `late_data_setup_ticks` is zero unless the peer deliberately delays SDA. `max_low_ticks` counts completed low intervals only. A status of 65 means one log entry plus the fault flag.

## Limits

I tested a single controller, ordinary seven-bit addresses and one data byte per transfer. I arm the target on an idle bus for one request. It does not implement a register file, decode a repeated START itself or check the final controller NACK. The controller has no arbitration or bus recovery. My digital model assumes ideal pull-ups. I still need to measure rise and fall times, pad delays, noise tolerance and voltage compatibility on a real board.
