# My passive SPI test fixture

I want to see both the controller and the device under test on a logic analyser. I laid out a small [unpowered KiCad breakout](fixture.kicad_pcb) that connects three rows of 2.54 mm headers. It is a wiring proposal for a future bench test. I have neither fabricated it nor verified the electrical behaviour on a board.

| Pin | J1 controller | J2 emulator | J3 high-impedance probe |
|---|---|---|---|
| 1 | Select | A0 | Select |
| 2 | Clock | A1 | Clock |
| 3 | Command | A2 | MOSI |
| 4 | Reply input | A3 | MISO |
| 5 | Leave open or input | B0 trigger | Trigger |
| 6 | Ground | Ground | Ground |

J4 mirrors select to B1. Pin 1 has a square pad. These are individual cable connections. The headers do not match a specific development board. The microcontroller would supply the stimulus independently of the Tiny Tapeout clock. Host programming, resets, power and the trigger pull-down belong on the external fixture.

The board has no power supply, level translation, protection, oscillator or fine-delay elements. Before physical use I would verify both boards' logic levels, common reference, pin assignments and drive direction. This wiring is for the SPI test only. I would use a separate pulled-up net for the 1-Wire test.

There is an important measurement limitation. A logic analyser can read a high or low but may not distinguish a driven level from a released line. I would run complementary bias tests and measure the transition on a scope before claiming the simulated high-impedance result holds on real hardware.

I regenerate the layout with `python3 generate.py`. CI checks for a changed board and runs `kicad-cli pcb drc --severity-error --exit-code-violations fixture.kicad_pcb`. This is a geometry and connectivity check against the supplied board file. I haven't verified a separate schematic, signal integrity or manufacturing constraints.
