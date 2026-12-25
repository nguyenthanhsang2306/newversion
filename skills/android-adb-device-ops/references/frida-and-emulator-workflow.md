# Authorized Frida & Android Emulator (AVD) Workflow

Use AVD emulators first whenever verifying scripts, hooks, or package behavior without risking a daily-driver physical phone.

## 1. Strict Authorization & Scope Boundary

Permitted strictly on:
- User-owned local test devices or local Android Virtual Devices (AVDs).
- Open-source, personally authored, or explicitly authorized target APKs in lab/audit workspaces.

Explicitly refused:
- Bypassing DRM, anti-bot/attestation gates, Play Integrity checks on third-party production services, banking/credential theft, or unauthorized exploitation of external systems.

## 2. Reproducible AVD Snapshot Baseline

Before running destructive or package-state tests on an emulator:
1. List available AVDs cleanly without touching system images:
   ```powershell
   emulator -list-avds
   ```
2. Boot a pinned emulator port (`-port <EVEN_PORT>`, yielding serial `emulator-<EVEN_PORT>`) with `-no-snapshot-save` so tests never pollute the baseline snapshot, verify exact serial in `adb devices -l`, and pin `-s <EMU_SERIAL>` on every command:
   ```powershell
   emulator -avd <AVD_NAME> -port 5556 -no-snapshot-save
   adb devices -l
   # Confirm <EMU_SERIAL> (e.g. emulator-5556) is present, then pin it:
   adb -s <EMU_SERIAL> wait-for-device
   adb -s <EMU_SERIAL> shell getprop sys.boot_completed
   adb -s <EMU_SERIAL> shell am get-current-user
   adb -s <EMU_SERIAL> shell getprop ro.build.fingerprint
   ```
   Wait until `sys.boot_completed` returns `1` (do not sleep arbitrary seconds blindly).
3. Record AVD API level, ABI (`x86_64` vs `arm64-v8a`), active `USER_ID`, `ro.build.fingerprint`, and Google APIs vs AOSP image type so tests distinguish emulator permissions (`su 0` availability) from stock non-rooted retail devices.

## 3. Loopback-Pinned Frida Server Hygiene

When authorized dynamic inspection requires `frida-server` (or Frida Gadget inside a debug-signed APK):

1. **Version & ABI Parity:** Match exact major.minor version between host `frida --version` and device `frida-server` binary matching `adb -s <SERIAL> shell getprop ro.product.cpu.abi` (`arm64-v8a` / `x86_64`). Mismatched versions cause silent transport hangs or target crashes.
2. **Non-Persistent Deployment + Loopback Binding:**
   - Stage binary cleanly under `/data/local/tmp/frida-server` (`chmod 700`), never remounting `/system` R/W unnecessarily.
   - Bind strictly to loopback inside device/host forwarding using pinned `-s <SERIAL>`:
     ```powershell
     adb -s <SERIAL> forward tcp:27042 tcp:27042
     adb -s <SERIAL> shell "/data/local/tmp/frida-server -l 127.0.0.1:27042 -D"
     ```
   - Connect host CLI via loopback: `frida -H 127.0.0.1:27042 -n <target_process>`.
   - **Never** expose `-l 0.0.0.0` on physical devices connected to untrusted Wi-Fi/USB networks.
3. **Clean Teardown & Port Hygiene:**
   Always terminate `frida-server` and clear port forwarding after inspection:
   ```powershell
   adb -s <SERIAL> shell pkill -f frida-server
   adb -s <SERIAL> forward --remove tcp:27042
   ```
   Verify zero leftover forwarding rules (`adb -s <SERIAL> forward --list`) and zero lingering `frida-server` PIDs.

## 4. Honest Reporting Tag Rules

| Verification Context | Allowed Claim Tag | Required Evidence |
|---|---|---|
| Host script review / dry-run JSON only | `STATIC_ONLY` | Script exit code + JSON preview plan |
| Tested against Android Emulator AVD | `EMULATOR_VERIFIED` | `avd_name`, pinned `<EMU_SERIAL>`, `user_id`, API level, ABI, `ro.build.fingerprint`, exact commands + outputs (note retail stock differences if AVD uses userdebug `su`) |
| Tested against physical USB phone | `REAL_DEVICE_VERIFIED` | Masked serial, `user_id`, API level, `build_fingerprint` summary, `pm` / `WAL` verification output + rollback verification |
