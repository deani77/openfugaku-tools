# X-M5 1.30 touchscreen: synthetic register probe

Status: **experimental emulator-only evidence**, not a hardware model or a camera firmware change.

## Static evidence

In a stock X-M5 1.30 checkpoint the `touchPanel` task is registered at 0x1529d00 (entry 0x1529500). The read and write helpers (0x15291c8 and 0x152923c) use I2C client descriptor 25 at 0x1a65670: (0x20, 0, 2, 1), selecting I2C2 at 0xff926000 and seven-bit target 0x20. Descriptor 26 is separate, address 0x3e. The task registers a callback through IRQ descriptor 0xac at 0x1a67720, whose INTID is 102. The callback signals event bit 4; the handler requests 12 bytes starting at register 0x03. The decoder forms two 12-bit coordinate pairs in six-byte records and converts them with max(0, 719 - raw_x), max(0, 479 - raw_y). These are logical coordinates, not a measured sensor size.

Unlike the 0x24 HID-over-I2C part used by X-T5/X-S20, the located X-M5 driver issues a register-pointer write followed by a read. No manufacturer/part number established.

## Experiment

Pinned Apple Silicon CLI build d518c608, Unicorn, stock firmware 1.30, setup-start/unicorn execution overlays, synthetic bars. Fork baseline dedc024b; its X-M5 boot manifest matches d518c608 byte-for-byte. No physical camera, network, modified firmware, personal images or checkpoint files were shared.

The stock manifest was extended **only for this test**:

```toml
[[window_options]]
base = 0xff926000
[window_options.set]
targets = [{address=0x20, part={kind="retained-registers"}}]

[[window_options]]
base = 0xff907000
[window_options.set]
input_irqs = [
  {port=0,pin=0,line=116,active_high=false},
  {port=0,pin=1,line=117,active_high=false},
  {port=0,pin=11,line=111,active_high=true},
  {port=19,pin=15,line=102,active_high=false}
]
```

Port 19 pin 15 is an **artificial test-only input**, not identified physical wiring. An 8.0-second clean baseline was saved with empty retained registers and interrupts inactive. Using a new copy of that emulator checkpoint, the target's `retained-registers` state received synthetic bytes at register 0x03 through 0x0e. Both seeds preserved the root, every other blob, and the actual firmware; all 167 archive blob hashes verified and only the single target-state blob differed. Injected GPIO low at 100 ms after restore; high at 200 ms. The control replays the identical single-contact seed without a pulse.

## Results

| Replay | Payload (hex) | 0x20 ACK | read/error count | Contact 0 (flag,x,y) | Contact 1 (flag,x,y) | I2C pointer/gen |
|---|---|---|---|---|---|---|
| Baseline 8s | none | no | 0/0 | 03,0,0 | 03,0,0 | 0/1 |
| Same seed, no IRQ, 1.5s | 025200810000fffff0ff0000 | no | 0/0 | 03,0,0 | 03,0,0 | 0/1 |
| Single contact, 1.5s | 025200810000fffff0ff0000 | yes | 1/0 | 80,125,350 | 03,0,0 | 15/20 |
| Two contacts, 0.6s | 0063018f0000026b11170000 | yes | 1/0 | 80,620,80 | 81,100,200 | 15/20 |

For each pulsed replay, the guest retained exactly all 12 injected bytes in its input buffer (0x227daa1…0x227daac), the read/error counters at 0x227dab0/0x227da9c were 1/0 and output contacts at 0x227daec and 0x227dafc matched the predicted logical coordinates. For the no-IRQ control, no target ACK was observed, read/error counters were 0/0 and the cached input remained zero. All four measured runs exited at the guest time limit, with no board failure, frontier or unmodeled system access. The stock firmware update SHA-256 remained the catalog value.

The first watched checkpoint could not be restored because hook wiring differed; a new clean baseline without watch hooks resolved it. Initial no-IRQ attempt using inline empty actions did not run; the same test without actions completed successfully. Neither setup failure is a touchscreen failure.

## Limits and next work

- Confirms guest IRQ-to-register-read and decoder behavior for synthetic packets. Does **not** establish actual controller protocol in full, electrical polarity, reset wiring, real touch responsiveness or application/UI gesture behavior.
- The retained-register target and dummy GPIO route are fixtures only. Do not add them to the production body catalog.
- Next: derive press/move/release and power/reset semantics; implement a dedicated part with modeled input/interrupt and state transitions; validate taps, drags, release, two contacts, bounds and checkpoint restoration on stock emulator. Keep physical firmware unchanged.
