---
name: embedded-bringup
description: "Use for cross-board physical hardware bring-up, schematic power-rail checks, battery/ESD safety stops, USB-UART/SWD wiring triage, I2C/SPI/I2S bus probing, or read-only hardware evidence/toolchain checks. Not for ESP-IDF/FreeRTOS SDK firmware (use esp32-firmware) or STM32 HAL/CubeMX code (use stm32-firmware)."
license: MIT-Custom
---

# Cross-board hardware bring-up

Use the user's language and retain canonical English technical terms.
Identify exact MCU, module, PCB revision, power path and failing stage.
Route ESP-IDF, Arduino-ESP32 and FreeRTOS implementation to `esp32-firmware`.
Route STM32 HAL, LL and CubeMX implementation to `stm32-firmware`.
Keep physical diagnosis independent of application code.

## Tag every hardware claim

1. `[Measured-Log]` — meter, scope, logic analyzer or serial log with conditions.
2. `[Datasheet / RM]` — part limits, reserved pins and charger equations.
3. `[Board-Schematic / PCB]` — exact revision routing, pulls and bridges.
4. `[Shop-Listing — Unverified]` — hypotheses only. Never power or assign pins
   from listings. Resolve mismatches with physical evidence and exact drawings.

## Electrical and battery hard stop

Stop before first power-on on any unresolved electrical hazard.
Refuse battery wiring, 1S/2S assembly or charging with missing or conflicting
cell identity, chemistry, ratings, BMS, charger IC or power-path evidence.
Never charge primary 3.0 V CR123A cells or solder directly to bare lithium cells.
A 0.05 V delta cannot establish safe pairing. Verify `R_PROG` from the actual
charger datasheet. A boost output label supplies no charge-current evidence.
Check polarity, rail-to-GND shorts after soldering, ESD precautions and
USB/boost back-feed isolation. Prefer verified USB alone for initial tests.
Keep 0.1 mm magnet wire off power rails and speaker leads.

## Five stages

Apply the safety gate before any device operation. Advance one stage at a time.

1. Compile for the verified FQBN or SDK target with correct memory flags.
2. Only after execution approval, flash and capture a clean boot banner.
   Distinguish native USB from a USB-UART bridge or SWD connection.
3. Measure 5 V and 3.3 V rails where applicable at idle and peak load.
4. Isolate one peripheral per test. Never transfer a pass across boards.
5. Add concurrency incrementally. Track rail droop, shared pins, DMA,
   bus contention and failures at each transition.

Use [bench checklists](references/hardware-bringup-checklists.md) before
wiring, probing clocks or interpreting display, camera and audio symptoms.
Check S3 GPIO19/20 before blaming USB loss. Start I2S in simplex mode
when clocks or pins conflict. Never ground a MAX98357A BTL output.

## Deliver evidence

Return a tagged BOM, PCB- and firmware-SHA-pinned pin table, conflict and
stop-gate decisions, per-block test matrix, sanitized log and missing evidence.
Use `./scripts/detect_toolchains.py` for read-only environment discovery (never install SDKs or alter PATH unasked) and `./scripts/hardware_evidence.py` for the 7-tier ladder (`DESIGN_ONLY` -> `HARDWARE_VERIFIED`) and physical flash/fuse/Option-Bytes safety stops.
Classify every claim honestly across all seven tiers (`HARDWARE_NOT_TESTED` when no physical board measurement exists).
Never claim hardware execution without a physical board. For missing readings state the next safe discriminating measurement.
Strip Wi-Fi credentials, tokens, device keys and private audio or video.
