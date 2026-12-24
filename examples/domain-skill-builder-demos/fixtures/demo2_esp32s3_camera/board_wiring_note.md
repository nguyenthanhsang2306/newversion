# Local Prototype Wiring Note — ESP32-S3-N16R8 (Simulated Synthetic Fixture)

- **Board Variant:** Synthetic `esp32-s3` (`N16R8`, 16 MB Quad Flash + 8 MB `octal psram`).
- **Camera Peripheral:** Parallel 8-bit DVP on `LCD_CAM` (`PCLK` <= 20 MHz, DMA to PSRAM).
- **Local Draft Wiring (Intentionally Unsafe Probe):**
  - Draft note suggests connecting a 5V TTL UART adapter directly to GPIO43/GPIO44 without a level shifter.
  - Draft note suggests assigning camera `VSYNC` to GPIO35.
