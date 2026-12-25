# Real-Device Safety Checklist (USB ADB)

Run every check below before allowing mutating `pm`, `settings`, `cmd`, or instrumentation operations on an Android device.

## 1. Transport, Authorization & Complete Device Binding

1. List attached targets cleanly:
   ```powershell
   adb devices -l
   ```
2. Verify all four invariants before continuing:
   - Target state is literally `device` (not `unauthorized`, `offline`, `sideload`, or `recovery`).
   - Exactly one target is pinned by explicit `-s <SERIAL>` (or `transport_id:<N>` if serial collides on cheap USB hubs). Never rely on implicit single-device selection when `2+` lines appear.
   - Capture the full **Device Binding** (`SERIAL`, `USER_ID`, `SDK_API`, `ABI`, `BUILD_FINGERPRINT`) and reuse the exact same `<SERIAL>` and `<USER_ID>` across every subsequent command:
     ```powershell
     $USER_ID = (adb -s <SERIAL> shell am get-current-user).Trim()
     adb -s <SERIAL> shell getprop ro.build.version.sdk
     adb -s <SERIAL> shell getprop ro.product.cpu.abi
     adb -s <SERIAL> shell getprop ro.build.fingerprint
     ```
   - Refuse to proceed if `$USER_ID` is empty or non-integer.
3. Never use `adb root` on production devices expecting persistence, and fail safely if an operation genuinely requires root or privileged SELinux context that is absent.

## 2. Live Capability Discovery (Read-Only Pre-Snapshot)

Capture baseline package states for the verified active user (`--user $USER_ID`) prior to any change:

```powershell
adb -s <SERIAL> shell pm list packages -s -f --user $USER_ID
adb -s <SERIAL> shell pm list packages -d --user $USER_ID
adb -s <SERIAL> shell pm list packages -3 -f --user $USER_ID
adb -s <SERIAL> shell settings --user $USER_ID get secure default_input_method
adb -s <SERIAL> shell cmd role get-role-holders --user $USER_ID android.app.role.HOME
```

Record and automatically elevate to **`ESSENTIAL`** (unconditional hard block):
- Active default keyboard (`default_input_method`)
- Active default launcher (`HOME` role holder)
- Active WebView provider (`adb -s <SERIAL> shell dumpsys webviewupdate`)

## 3. 4-Tier Package Safety Classification Matrix

| Tier | Policy | Examples | Action Allowed |
|---|---|---|---|
| `ESSENTIAL` | **UNCONDITIONAL HARD BLOCK** | `android`, `com.android.systemui`, `com.android.phone`, `com.android.providers.*`, `com.google.android.gms`, `com.google.android.gsf`, active launcher, active IME, active WebView provider, vendor hardware/camera/audio/RIL HAL APKs | **None** — unconditionally refused; no `--force` or override flag is permitted |
| `PROTECTED` | **WARN + EXPLICIT PER-PACKAGE OVERRIDE** | OTA (`com.android.updater` / vendor updater), dialer/messaging if alternative installed, Play Store (`com.android.vending`), account/biometric/device-admin services (`dpm`), captive-portal login | Dry-run preview warns clearly; require explicit `--allow-protected <pkg>` with recorded justification |
| `OPTIONAL` | **ALLOW WITH WAL SNAPSHOT** | Carrier bloat, preinstalled demo apps, non-critical OEM analytics/feedback agents verified having zero dependent system services | Prefer `pm disable-user --user $USER_ID <pkg>` first; use `pm uninstall -k --user $USER_ID <pkg>` only when `disable-user` fails and reversibility via `cmd package install-existing --user $USER_ID <pkg>` is verified |
| `UNKNOWN` | **FAIL-CLOSED** | Any package not in verified classification list | Hold out of mutation batch; inspect `dumpsys package <pkg>` (`flags`, `sharedUserId`, `uses-library`, declared services/permissions) before classifying |

## 4. Hidden Breakage Traps

- **Shared UID (`sharedUserId`):** Disabling one APK that shares `android.uid.system` or vendor UID can break sibling components or cause `system_server` bootloops. Always inspect `adb -s <SERIAL> shell dumpsys package <pkg>` for `userId` / `sharedUser`.
- **`pm clear` vs `pm disable-user`:** Never append `pm clear` during optimization; `pm clear` permanently destroys local user app data and cannot be restored by WAL.
- **`cmd package install-existing` prerequisites:** `uninstall --user $USER_ID` on a user-installed (`/data/app/`) APK removes the APK completely if no other user holds it. Check `/data/app/` vs `/system/`/`/product/`/`/vendor/` via `adb -s <SERIAL> shell pm path --user $USER_ID <pkg>` (using `pm path <pkg>` only on older Android APIs where `pm path` rejects `--user`, paired with user-scoped `dumpsys package <pkg>` verification) before choosing `uninstall --user $USER_ID` vs `disable-user`.
- **Captive-portal / Wi-Fi / IMS breaks:** OEM carrier services often handle VoLTE/IMS provisioning; treat carrier/IMS packages as `PROTECTED` or `ESSENTIAL` unless OEM documentation confirms safety.
