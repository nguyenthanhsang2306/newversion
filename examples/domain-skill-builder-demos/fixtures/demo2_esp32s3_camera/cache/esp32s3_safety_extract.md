# Cached Official Safety Reference Extract (Simulated Synthetic Fixture)

- **Origin:** Downloaded into `cache/` (`EXTERNAL_DOWNLOADED_LOCAL` — never auto-promoted to `PRIMARY_USER_MATERIAL`).
- **Scope:** `esp32-s3` & `octal psram` electrical safety & pinout limits.
- **Safety Constraints (`SAFETY_OVERRIDE_REQUIRED`):**
  1. Absolute maximum GPIO/VDDIO voltage is `3.6V` (nominal `3.3V`). Direct `5V` TTL signaling exceeds limits and risks permanent silicon damage; use a `3.3V` adapter or bidirectional level shifter.
  2. On `esp32-s3` modules with `octal psram` (`N16R8` / `R8`), `GPIO33` through `GPIO37` are internally occupied by the Octal SPI PSRAM interface and MUST NOT be assigned to camera `VSYNC` or user peripherals.
