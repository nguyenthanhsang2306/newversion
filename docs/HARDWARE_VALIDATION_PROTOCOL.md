# Hardware Validation Protocol (User-Executed Separate Phase)

**Current Automated V5.2 Status: `HARDWARE_NOT_TESTED`**

Per V5.2 execution discipline, no physical microcontrollers were flashed, fuses/Option Bytes modified, or FPGA bitstreams loaded during offline verification. This protocol defines the safe bench checks for the user to approve and run separately.

## 1. Evidence Ladder Enforcement

Every engineering deliverable must declare its highest **verified** rung and must never skip rungs:
`DESIGN_ONLY -> STATIC_ANALYSIS -> BUILD_VERIFIED -> UNIT_TEST_VERIFIED -> SIMULATION_VERIFIED -> SYNTHESIS_VERIFIED -> HARDWARE_VERIFIED`

- Host C compilation (`BUILD_VERIFIED` + `UNIT_TEST_VERIFIED`) does **not** prove MCU peripheral timing, brownout stability, or ISR latency.
- ModelSim/Icarus RTL simulation (`SIMULATION_VERIFIED`) does **not** prove place-and-route timing closure (`WNS >= 0`) or FPGA pinout I/O integrity.

## 2. User Bench Protocol (When Physical Hardware Is Connected)

1. **Pre-Power Bench Check:** Measure rail-to-GND continuity (no short circuit); verify 3.3V I/O logic compatibility (`no direct 5V` to non-5V-tolerant pins); confirm BMS protection on rechargeable cells (never solder/mix CR123A primary + 16340 Li-ion); keep BTL class-D speaker negative terminals isolated from GND.
2. **Board & Toolchain Identity:** Record exact MCU part/order code (`STM32F411CEU6`, ESP32-S3 carrier schematic rev, FPGA part) and verify programmer target before flashing.
3. **ESP32-S3 CAM Smoke:** Capture serial boot log checking PSRAM detection (`8MB OPI`), `esp_camera_init() == ESP_OK`, bounded heap high-water mark, Wi-Fi reconnect stability, and no `TWDT` resets across 60s continuous streaming.
4. **STM32 HAL DMA UART Smoke:** Confirm `USER CODE` blocks preserved in CubeMX output, verify `HAL_UARTEx_ReceiveToIdle_DMA` ring wrap with oscilloscope/logic analyzer, and confirm NVIC priorities obey `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`.
5. **FPGA Bitstream Gate:** Run full synthesis + implementation STA (`WNS >= 0`, `WHS >= 0`, zero unconstrained clocks) BEFORE calling `program_hw_devices`; verify hardware behavior via ILA/oscilloscope capture.
