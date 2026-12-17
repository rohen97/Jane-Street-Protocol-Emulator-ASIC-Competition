# Can the last sample ever be lost?

Suppose a controller gives a sensor four chances. On the last clock of chance four the sensor finally replies. Two facts are true at once. The time is up and the reply is present. If I check the timer first, I report a broken sensor even though the controller got its answer.

I tested that exact sequence [at the pins](../test/v2_reactive.v). Then I asked a broader question. Can any timer value or retry count make a running wait discard a match it has already sampled?

## How I checked

I used Yosys to look for a counterexample in [one four-pin engine](../src/project.v). Both engines use this same module. The [proof script](../test/prove_v2.py) adds observations to a temporary copy, keeping the real instruction fetch, input synchronizer, program memory and log memory. I let the solver choose their initial contents and the inputs.

I first checked that a clock in reset establishes the basic rules. Then I let the solver start in any state that satisfies those rules and asked if one clock could break them. If the first state is safe and a step from any safe state stays safe, the rules hold for any number of clocks. That is the induction argument.

I also wrote down the expected next state for individual operations and checked it against the actual circuit, one clock at a time.

| Question | What I established |
|---|---|
| Can a delayed reply lose to a timeout? | Outside an AUTO interruption, a match on any wait advances the program, including on the final sample. An earlier miss keeps waiting and advances the timer. |
| Can replaying the configuration give me unlimited retries? | A fresh start resets the miss count. Reapplying the limit preserves it. A retryable miss below the limit increments the count and returns to instruction zero. A terminal timeout sets the fault flag and releases the pins. |
| Can the event log overwrite an earlier observation? | There are at most 16 entries. I check the time, tag and payload against the chosen slot. When full, only a rolling log can replace the oldest record. Frozen records stay unchanged. Overwrites or suppressed events set overflow. An AUTO cut stores the PC and loop count and transfers control to the configured label with outputs disabled. The program length also stays within 32 words. |
| Can one trigger erase another on the same clock? | During execution, an incoming signal survives simultaneous consumption of an earlier signal. Several unconsumed signals still occupy one bit. |
| Can an open-drain pin actively drive high? | A changed open-drain pin releases a requested high and pulls down an enabled low. No enabled pin in open-drain mode drives high. An idle or disabled engine releases all four pins. |

**Which pins can I safely connect together?** I checked one extra rule separately. I choose a fixed mask of permitted output pins. If each executed output instruction stays inside that mask, the engine never enables an output outside it. Two programs with disjoint masks on corresponding connected wires therefore cannot both drive the same wire. I still have to choose compatible programs and wiring. The hardware does not police those masks.

## I deliberately broke the deadline rule

I ran a five-step example. Reset, load a one-sample wait for a low pin, start, observe low, then inspect the result. The real engine advanced. In a temporary copy I changed the logic so reaching the deadline alone caused a timeout, even with a match. The solver found the failure on that same example. The test requires that counterexample to pass.

## Reproduce the check

Run the following from the repository root. I used Yosys 0.52 and Python 3.

```sh
python3 -B test/prove_v2.py
```

The proof works with binary values at clock boundaries. The timer starts when the wait executes. A pin match uses the sample **after** synchronization. Reset, abort, a new start and disabling the lane can interrupt execution. I make no claim about a transition arriving between samples, metastability, board delays or electrical contention with an external driver. I proved local rules for a lane. The [live SPI experiment](reactive.md) separately checks how two lanes, a host and a controller work together. Arbitrary programs can loop forever.
