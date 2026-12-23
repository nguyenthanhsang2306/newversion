# Bench checklists for Arduino/AVR, ESP32 and STM32

## Before energy or battery work

- Verify board supply input, polarity, permitted current, ground reference,
  connectors, ESD handling and fume extraction for soldering. With power
  removed check resistance and continuity for shorts and misplaced bridges.
  Review the intended test point and instrument ground before probing.
- Stop on mixed labels such as "16340 CR123A". Never charge a primary
  CR123A, series/parallel-wire unidentified cells or solder to bare cells.
  Even < 0.1 V difference (including 0.05 V) cannot prove capacity, internal
  resistance or safe matching. Keep the pack disconnected when uncertain.
- Require exact part, chemistry, nominal and maximum charge voltage,
  continuous C-rate and cell condition. Verify chemistry-specific limits
  (Li-ion and LiFePO4 differ), matching 1S/2S protection and BMS, charger
  marking, actual R_PROG resistor and IC current equation. A 5 V 2 A boost
  output at 90% efficiency would draw about 10/(0.9 × 3.7) = 3.00 A
  from a 3.7 V cell. This says nothing about charging current.
- Exclude dual 5 V feeds unless a verified power mux prevents back-feeding.
  Check USB, boost and debug-adapter power paths together. Prefer a verified
  USB supply alone. Stop on unexpected current, heating, odor or rail collapse.
- For 0.1 mm diameter copper with resistivity $1.68\times10^{-8}\,\Omega\,\mathrm m$, $R/L=\rho/(\pi r^2)$ gives about 2.14 Ω/m.
  Two 10 cm leads at 1 A drop about 0.43 V. Restrict enameled wire of
  this size to short low-current signals. Inspect stripping and insulation.
  Never use it for main power or 8 Ω speaker leads.

## Identify clock, console and reserved nets

1. Compare schematic oscillator, clock source and reset/boot strap levels
   with the datasheet and observed boot log. Use a suitable high-impedance
   probe on an approved buffered clock point. Avoid loading crystal pins.
2. On ESP32-S3-WROOM-1-N16R8, the suffix describes 16 MB flash and 8 MB
   octal PSRAM. Check GPIO26–32 for flash and GPIO35–37 for octal memory.
   Check straps GPIO0, 3, 45 (VDD_SPI) and 46. Confirm the PCB routing of
   TFT_DC, I2S_WS and CAM_D0 separately. On classic ESP32 reserve flash
   GPIO6–11 and respect input-only GPIO34–39. Recheck the exact variant.
3. Trace S3 native USB GPIO19/20 (D−/D+) separately from CH340/CP2102 UART0.
   If USB disappears at LCD init, check for SPI reuse even with
   `ARDUINO_USB_CDC_ON_BOOT=1`. Compare a known LCD-disabled build
   (`DISABLE_LCD` when available) and external UART0 logs. Look for a 1 Hz
   heartbeat and flash/PSRAM sizes. Verify the camera separately.
4. For STM32 check `NRST`, `BOOT0`, SWDIO/SWCLK (often PA13/PA14), target
   reference voltage, common GND, Nucleo solder bridges and IOC locks.
   Cross UART TX/RX and confirm logic levels. Use compatible 3.3 V logic
   adapters for 3.3 V targets. Level-shift UNO 5 V signals unless tolerance
   is verified.
5. Measure at the board under Wi-Fi TX, backlight and audio peaks. Compare
   minima to the exact operating range and brownout settings. Investigate
   S3 dips below 3.0 V without assuming a universal trip threshold.

## Probe one block at a time

- I2C — check idle levels, effective parallel pulls and rise times. Evaluate
  4.7 kΩ to 3.3 V only for a compatible bus. Probe a documented address
  or use a single-device scanner only when safe. Confirm ACK and identity.
- SPI — trace CS, mode, clock, MOSI/MISO and reset. A slow UNO pass only
  establishes panel life. On a verified setup compare 40, 10 and 4 MHz
  within ratings. Record the first frequency with clean edges and correct data.
- ST7789/ST7735/ILI9341/SSD1306 — check interface selection, `TFT_HAS_CS`,
  VCC vs regulator input, CS/RST timing and BL drive. Use R/G/B/W/black
  fields where supported and a four-corner border for offset, inversion,
  orientation, RGB/BGR and reset recovery. Check DMA/PSRAM buffer eligibility.
- OV2640/OV5640 — check LDOs and supported XCLK (compare 10–20 MHz only
  where specified). Check SCCB address (commonly 7-bit 0x30/0x3C respectively)
  and read sensor ID registers before VSYNC/HREF and DMA. Use one QVGA JPEG
  buffer for 100 frames. Record decodes, errors, ms/frame, heap and drops
  with and without authorized private-network Wi-Fi traffic.

## Audio isolation

- Keep simplex for 16 kHz mic and 24 kHz amp until clocks are reconciled.
  Shared-port duplex needs compatible BCLK and WS. Compare duplex macros
  for GPIO4–7 against OV2640 SIOD/SIOC/VSYNC/HREF on the actual board.
- INMP441 at 3.3 V, Philips I2S — verify L/R selection (GND left, VDD right).
  Expect 24 signed bits in two 32-bit slots, BCLK = 64 × 16 kHz = 1.024 MHz.
  Compare 5 s silence with 5 s speech at fixed distance using only RMS,
  clipping and zero fraction. Check sign extension and alignment before PCM16.
- Never drive an 8 Ω speaker from GPIO. Verify a rated MAX98357A Class-D
  stage with the speaker across OUT+ and OUT− only. Never ground OUT− or
  attach an earth-referenced clip to either output. Check SD/GAIN straps
  and supply decoupling against the breakout design (review 100 µF or more
  plus 0.1 µF on a compatible 5 V supply). Start with a soft 1 kHz tone.
  Never infer 8 Ω output power from a 4 Ω rating.

## Evidence sheet

```text
BOM item | marking | provenance tag | certainty | unresolved limit
PCB rev | firmware SHA | net | pad | voltage | owners | conflict
Safety gate | evidence | stop/release | missing check
Stage | block | stimulus | expected | measured | verdict | redacted log
```

Example — USB vanishes at LCD initialization with no rail capture.
Keep pin reuse and brownout as competing hypotheses. Request the net map,
independent UART log and time-aligned rail minimum before assigning cause.
