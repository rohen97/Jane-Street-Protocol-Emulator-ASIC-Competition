# A sensor that changes its answer while the test runs

I wanted to answer a practical question. When a controller receives one corrupt reading in a stream of good readings, can I point to the exact transfer that went wrong?

My first sensor program repeated a word I chose before starting. I could send a good reading or a bad one, but changing that choice took a new program. I moved the decision into the chip. One engine reads the incoming command and chooses a reply. The other can put a pulse on a spare wire so a logic analyser knows exactly when to capture the fault.

## One start, seven live requests

I used an external simulated controller with [SPI mode 0 timing](https://onlinedocs.microchip.com/oxy/GUID-A9964E93-D46C-42E6-98D2-4ED783ABB2CE-en-US-2/GUID-0E901CC4-8D8D-458D-8FF5-8898F0C41259.html). I chose the command meanings for this experiment. This is a programmable test device. A physical AS5040 does not use this command interface.

| Command from the controller | Reply on the wire | What the trigger does |
|---|---|---|
| `0x25` | `0x5560`, my test reading with even parity | Stays quiet |
| `0xA5` | `0x5561`, the same reading with its parity bit flipped | Pulses for four clocks |
| Any other value | `0xFFFF`, my unknown-command response | Stays quiet |

With both engines started once, the [fixture](../test/v2_reactive.v) sent the following seven requests. The host interface stayed idle throughout the exchanges.

```text
Request      25      A4      A5      A5      25      E5      A5
Reply      5560    FFFF    5561    5561    5560    FFFF    5561
Pulse         ·       ·     yes     yes       ·       ·     yes
```

I included two commands that differ from `A5` by just one bit. Neither fired the trigger. Two consecutive `A5` requests produced two separate pulses. I also checked the return to a good reading immediately after a bad one.

## How I kept the timing predictable

At 50 MHz one chip clock lasts 20 ns. The simulated SPI clock runs at 1 MHz. After the eighth command bit the controller allows half a serial clock period, 500 ns, before sampling the first reply bit. I use that interval to choose the reply and coordinate the two engines.

1. Engine A samples the eight request bits. A branch compares the latest byte with the command values stored in its program.
2. For `A5`, A signals B and loads the changed reply. For the other commands, A selects the appropriate word without signalling. I added one idle instruction to the shorter path so all three decisions take the same time.
3. On a fault, both engines record the same timestamp. Two clocks later A enables its response wire and B raises its trigger. On other commands A still starts at the same time.

![At clock 10 A begins the faulty SPI reply and B raises an 80 ns trigger. Only the last bit differs between the two words.](figures/v2-trigger.png)

The green trace shows when A starts driving the reply wire. The first bit is zero, so watching the data level alone could hide that moment. I use the purple pulse to mark the start of the transfer, then keep recording through the final parity bit. At 1 MHz I would allow at least 16 µs after the trigger to capture all 16 bits. The diagram uses simulation data. The lower panel compares two separate transfers.

[Measured exchanges](verification/v2/trigger.txt) list the command, reply, launch offset, trigger offset and pulse width in chip clocks. A trigger offset of −1 means no pulse. I used the [capture script](../tools/capture_trigger.py) and [plotting script](../tools/plot_trigger.py) to reproduce the figure.

I count the first chip clock edge after the last falling command edge as zero. Both outputs start at offset 10 on a fault. In this fixture the falling edge is halfway between chip clocks. The launch therefore occurs 210 ns after that edge, leaving 290 ns before the controller samples. The trigger lasts 80 ns. These are digital simulation intervals. The margin on a board would also depend on the input phase, pads and wiring.

After the run, I read both event logs through the host pins. The paired records had timestamps **2,868**, **4,094** and **7,772**. A recorded the latest two command bytes. B recorded an event each time it received the trigger. These are two independent records with a common clock.

## Reproduce it

Run these commands from the repository root with Python 3.10+ and Icarus Verilog.

```sh
python3 -B test/v2_reactive.py
python3 tools/v2_reactive.py responder
python3 tools/v2_reactive.py trigger
```

The [generator](../tools/v2_reactive.py) prints one 24-bit word per line. Load the 24-word responder in A and the seven-word trigger in B. I use pin group A for select, clock, controller data and device data on `uio[0]` through `uio[3]` in that order. The trigger uses `uio[4]` with an external pull-down. The host sends `0x4A` to start and `0x4B` after the last exchange to stop, then reads the logs. The [checker](../test/v2_reactive.py) compares the observed words, output enables, trigger timing and pulse widths with fixed expectations.

## Limits I checked

- **Switching modes must release the wires.** I left dual mode while both engines were driving, checked that all eight pins released, and tried to re-enter while the byte program was running. Only an idle engine accepted the switch. The dual banks were empty on re-entry. The original byte program still ran when I returned.

- **A trigger is one pending bit.** If two signals arrive before B starts waiting they merge. If B consumes one signal while the next arrives, the new signal remains pending. I checked both cases, a signal on the last usable clock, one too late, and a wait crossing 4,096 clocks.
- **This program has a finite listening window.** Four ordinary reads outlasted my original 4,096-clock trigger window. I now test the fifth request and its aligned pulse at every regression. B waits up to 1,048,576 clocks (20.972 ms) per event. A still allows only 4,096 clocks (81.92 µs) per pin wait. Check both banks for timeout after a run.
- **A missing device can exhaust a retry budget.** I separately tested limits of 1, 4, 16, 17 and 64 attempts and the default of 64. A reply on the final allowed sample still wins. On sustained silence a full 16-entry log preserves the first records and flags overflow.
- **Bad images must stay stopped.** I tested one through five trailing nibbles, a full 32-word bank, a 33rd word and a clean reload. A complete valid image ran again after clearing the affected bank.
