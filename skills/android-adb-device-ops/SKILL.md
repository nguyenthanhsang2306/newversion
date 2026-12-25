---
name: android-adb-device-ops
description: Use when automating Android device inspections, USB ADB workflows, safe package disable/restore with WAL state-machine recovery, rollback conflict handling, or authorized Frida and AVD emulator instrumentation. Not for STM32/ESP32 MCU bring-up, kernel driver compilation, generic app bugs, or unauthorized bypass.
license: MIT-Custom
---

# Android ADB Device Operations & Safe Recovery (V5.1)

Safely inspect, automate, optimize, and restore Android devices over USB ADB or AVD emulators using a pinned device binding (`serial`, active `user_id`, `build_fingerprint`), 4-tier package protection, and conflict-aware WAL rollback.

**Sibling Boundaries:**
- Bare-metal MCU/RTOS hardware bring-up or firmware flashing -> `embedded-bringup`, `esp32-firmware`, `stm32-firmware`.
- Generic codebase stack traces or build failures unrelated to Android ADB/package state -> `plan-first-debugger` or `software-engineering-workflow`.
- TinyML / quantized NN export and physics sim-to-real -> `sim-to-real-edge-ai`.
- Local repository/course KB indexing (`.domain-kb/`) -> `domain-skill-builder`.

## Non-Negotiable Safety Gates

1. **Pin Complete Device Binding First:** Enumerate targets (`adb devices -l`), verify `device` state (not `unauthorized`, `offline`, or `recovery`), resolve active user (`am get-current-user`), record `ro.build.fingerprint`, and pin every command with `adb -s <SERIAL>` and `--user <USER_ID>`. Refuse mutating runs if multiple devices appear without explicit serial selection, or if serial/user/fingerprint mismatches a loaded WAL (**unconditional hard stop**).
2. **Dry-Run & User Approval:** Run read-only inspection and print the exact planned action list (`--dry-run` / preview) before modifying device state (`pm`, `cmd`, `settings`, `adb forward`, `frida-server`). Never blindly execute `--force`, `pm clear`, or destructive factory actions.
3. **Authorization Boundary:** Only operate on user-owned hardware, personal AVDs, or explicitly authorized test targets/APKs. Refuse requests to bypass access controls, anti-cheat/DRM protections, or device lock screens.
4. **Honest Evidence Reporting:** Label verification outcomes strictly by environment tier: `STATIC_ONLY`, `EMULATOR_VERIFIED`, or `REAL_DEVICE_VERIFIED` (include masked serial, API level, and exact command outputs; never extrapolate emulator runs to physical phones).

## Workflow

### Step 1: Pre-Flight & 4-Tier Package Classification
Inspect target device properties (`ro.build.version.sdk`, `ro.product.cpu.abi`, `ro.build.fingerprint`, active `user_id`, default IME, launcher, WebView provider) and classify every candidate package strictly using [real-device-safety-checklist.md](./references/real-device-safety-checklist.md):
- `ESSENTIAL` — system UI, telephony/IMS, Android framework, WebView/GMS core, active IME, active launcher -> **UNCONDITIONAL HARD BLOCK** (never disable or uninstall; no batch override).
- `PROTECTED` — OTA updater, account/sync auth, dialer, biometrics, carrier config -> **WARN + EXPLICIT PER-PACKAGE OVERRIDE** with recorded reason.
- `OPTIONAL` — verified removable bloatware/telemetry with no core dependents -> eligible for reversible `disable-user` / `uninstall --user <USER_ID>` only after snapshot.
- `UNKNOWN` — uncatalogued packages -> **FAIL-CLOSED** until inspected via `pm path`, `dumpsys package`, and dependent check.

### Step 2: WAL State Machine (`optimize` / `restore`) & Conflict Refusal
Every batch mutation executes under a sequential Write-Ahead Log state machine per [wal-state-machine-and-rollback.md](./references/wal-state-machine-and-rollback.md):
- **Optimize flow:** `IDLE -> PREFLIGHT_PINNED -> SNAPSHOTTED -> WAL_INTENT_LOGGED -> APPLYING -> COMMITTED | ABORTED_PARTIAL`. Store observed package state in `actual_post_state` and operation outcome separately in `status`.
- **Restore flow:** `WAL_LOADED -> DEVICE_MATCHED -> DRIFT_CHECK -> RESTORING -> VERIFIED | CONFLICT_HALTED | ABORTED_PARTIAL`. Persist per-entry progress before each restore step.
- **Conflict Handling & Recovery:** Compare live package state and `versionCode` against WAL `expected_post_state` and device binding before restoring. On drift (user re-enabled `APPLIED` package, OTA `versionCode` change, missing APK, or device mismatch), halt (`CONFLICT_HALTED`), emit a per-package diff, and never apply blind `--force`. Reconcile any interrupted WAL (`WAL_INTENT_LOGGED`, `APPLYING`, `ABORTED_PARTIAL`, or `RESTORING`) read-only into `RECONCILED_PARTIAL` or `CONFLICT_AMBIGUOUS_RESTORE` before launching another `restore` (`RECONCILED_PARTIAL -> DRIFT_CHECK -> RESTORING`) or `optimize`.

### Step 3: Authorized Frida & Emulator Workflow
When dynamic instrumentation or sandboxed validation is explicitly requested, follow [frida-and-emulator-workflow.md](./references/frida-and-emulator-workflow.md): pin the emulator serial from `adb devices -l` (`adb -s <EMU_SERIAL> wait-for-device`), validate AVD snapshot baseline first, match `frida-tools` / `frida-server` major.minor + ABI, bind strictly over loopback `adb -s <SERIAL> forward tcp:27042 tcp:27042` (never `0.0.0.0`), run non-persistently under `/data/local/tmp/`, and verify clean process/port teardown.
