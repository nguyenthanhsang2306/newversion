# WAL State Machine & Safe Rollback Conflict Handling

Every multi-package `optimize` or `restore` operation MUST run under a deterministic Write-Ahead Log (WAL) so interrupted USB cables, mid-batch `SecurityException` errors, or post-optimize OTA updates never corrupt device state.

## 1. WAL Record Schema (On-Disk JSON, Atomic Write + Fsync)

Store WAL journals local-only outside target Android device storage (e.g. host workspace run folder, never world-readable shared temp). Strictly separate **observed package state** (`pre_state`, `expected_post_state`, `actual_post_state`) from **operation outcome** (`status`):

- Allowed package states: `"enabled"`, `"disabled"`, `"disabled-user"`, `"uninstalled-for-user"`, `"not-installed-for-user"`, or `null` (not yet probed).
- Allowed entry `status` values: `"PENDING"`, `"SKIPPED_NOOP"`, `"APPLIED"`, `"FAILED_PREFLIGHT"`, `"ERROR"`, `"CONFLICT"`, `"RESTORE_IN_PROGRESS"`, `"RESTORED"`.

```json
{
  "schema_version": "1.0.0",
  "tx_id": "20261225T120000Z-a1b2c3d4",
  "op": "optimize",
  "phase": "WAL_INTENT_LOGGED",
  "device_binding": {
    "serial": "R58N123456A",
    "android_api": 34,
    "user_id": 0,
    "build_fingerprint": "vendor/model/dev:14/..."
  },
  "entries": [
    {
      "package": "com.vendor.analytics",
      "safety_tier": "OPTIONAL",
      "pre_state": "enabled",
      "pre_version_code": 140200,
      "pre_code_path": "/product/app/VendorAnalytics/VendorAnalytics.apk",
      "planned_action": "disable-user",
      "expected_post_state": "disabled-user",
      "actual_post_state": null,
      "status": "PENDING"
    }
  ]
}
```

## 2. Explicit State Transitions

### `optimize` State Machine

| From Phase | Guard Condition | To Phase | Journal Action |
|---|---|---|---|
| `IDLE` | Single `-s <SERIAL>` pinned (`device`), integer `user_id` & `build_fingerprint` captured, 0 `ESSENTIAL`/`UNKNOWN`/unapproved `PROTECTED`, 0 unclosed prior WAL | `PREFLIGHT_PINNED` | Lock binding in memory |
| `PREFLIGHT_PINNED` | Live `pre_state`, `pre_version_code`, and `pre_code_path` probed for every package (`--user $USER_ID`); no-op items already at target marked `status: "SKIPPED_NOOP"` | `SNAPSHOTTED` | Freeze pre-state snapshot |
| `SNAPSHOTTED` | Journal written atomically + fsynced before 1st mutation | `WAL_INTENT_LOGGED` | Persist intent |
| `WAL_INTENT_LOGGED` | Begin executing pending entries sequentially | `APPLYING` | Update `phase` atomically |
| `APPLYING` | For each entry: execute `adb -s <SERIAL> ... --user $USER_ID`, re-probe live package state into `actual_post_state`, and record outcome (`"APPLIED"`, `"FAILED_PREFLIGHT"`, or `"ERROR"`) in `status` | `COMMITTED` (all finished cleanly) or `ABORTED_PARTIAL` (transport drop / mid-batch abort) | Flush updated entry + final `phase` |

### `restore` State Machine

| From Phase | Guard Condition | To Phase | Journal Action |
|---|---|---|---|
| `WAL_LOADED` | Connected `serial`, `user_id`, and `build_fingerprint` match `device_binding` (any mismatch -> **unconditional hard stop** `CONFLICT_DEVICE_MISMATCH`) | `DEVICE_MATCHED` | Verify device identity |
| `DEVICE_MATCHED` | Probe live state & `versionCode` for every entry in reverse order (`entries[::-1]`) | `DRIFT_CHECK` | Classify every entry |
| `DRIFT_CHECK` | 0 conflicts across all entries (entries with `status == "SKIPPED_NOOP"` or already journal-confirmed `status == "RESTORED"` with `live_state == pre_state` become `NOOP_ALREADY_RESTORED`; entries with `status == "APPLIED"` and `live_state == expected_post_state` + unchanged `versionCode` are `CLEAN_MATCH`) | `RESTORING` (if 0 conflicts) or `CONFLICT_HALTED` (if >=1 conflict) | Persist conflict diff or `RESTORING` intent |
| `RESTORING` | Before each `CLEAN_MATCH` entry, flush `status: "RESTORE_IN_PROGRESS"`; execute reverse-order restore, re-probe live state into `actual_post_state`, verify `actual_post_state == pre_state`, then set `status: "RESTORED"` | `VERIFIED` (all confirmed) or `ABORTED_PARTIAL` (transport drop / mid-restore error) | Checkpoint per-entry before/after restore |
| `RECONCILED_PARTIAL` | User confirms interrupted journal diff from read-only recovery; re-run `DEVICE_MATCHED` and `DRIFT_CHECK` across remaining unresolved entries (`APPLIED` / `RESTORE_IN_PROGRESS`) | `DRIFT_CHECK` -> `RESTORING` (0 conflicts) or `CONFLICT_HALTED` (>=1 conflict) | Never skip `DRIFT_CHECK` or start a new `optimize` before `VERIFIED` |

## 3. Rollback Conflict Matrix & Anti-`--force` Policy

NEVER resolve rollback conflicts with blind `--force`, `pm enable` over uninstalled-for-user packages, or blanket `cmd package install-existing` loops without inspecting root cause:

| Conflict Type | Detection Signal | Safe Handling | Forbidden Action |
|---|---|---|---|
| **User Re-Enabled / External Drift** | Entry has `status == "APPLIED"` (`expected_post_state != pre_state`), yet live state is already `pre_state` (e.g., user manually re-enabled) or another unexpected state | Transition to `CONFLICT_HALTED` (`CONFLICT_USER_MODIFIED`), preserve current user state and emit diff | Silently treating external reversal as `NOOP` or blindly forcing back to old `pre_state` |
| **OTA Updated System APK** | `live_version_code != pre_version_code` or `build_fingerprint` changed or `/data/app` updated overlay appeared | Transition to `CONFLICT_HALTED`, report old vs live `versionCode` and fingerprint | Overwriting/downgrading APK or wiping app data (`-d` / `pm clear`) |
| **APK Physically Missing** | `pm path --user $USER_ID <pkg>` empty (with legacy API `pm path <pkg>` fallback) and system image copy gone (user-installed APK deleted) | Mark `CONFLICT_MISSING_APK`, report manual APK reinstall path needed | Retrying `pm enable` in a loop or running `--force` |
| **Device / User / Fingerprint Mismatch** | Connected `serial`, `am get-current-user`, or `ro.build.fingerprint` differs from WAL `device_binding` | **Unconditional hard refuse** (`CONFLICT_DEVICE_MISMATCH`) | Proceeding on another phone/user or overriding binding with `--force` |
| **Interrupted Prior Transaction** | Unclosed WAL has `phase in {"WAL_INTENT_LOGGED", "APPLYING", "ABORTED_PARTIAL", "RESTORING", "RECONCILED_PARTIAL"}` | Run read-only reconciliation before allowing any new `optimize` or `restore`; `APPLIED` (no journal `RESTORE_IN_PROGRESS`) at `pre_state` stays `CONFLICT_USER_MODIFIED` rather than assumed restored | Launching a second `optimize` on top of an unclosed journal or auto-promoting ambiguous state to `RESTORED` |
| **Ambiguous Interrupted Restore** | Entry in `RESTORE_IN_PROGRESS` (or unconfirmed mid-restore state) lacks proof that live state + `versionCode` safely reached `pre_state` | Record live observation, emit `CONFLICT_AMBIGUOUS_RESTORE` / `CONFLICT_HALTED` with before/after diff for manual confirmation | Marking an unverified `RESTORE_IN_PROGRESS` entry `RESTORED` without live post-probe confirmation |

## 4. Recovery Sequence on USB Disconnect (Optimize or Restore)

1. Reconnect the same physical device (`adb devices -l`), verify `-s <SERIAL>`, `$USER_ID`, and `ro.build.fingerprint` match `device_binding`.
2. Load any unclosed WAL where `phase in {"WAL_INTENT_LOGGED", "APPLYING", "ABORTED_PARTIAL", "RESTORING", "RECONCILED_PARTIAL"}`.
3. Probe live state and `versionCode` (`adb -s <SERIAL> shell dumpsys package <pkg>`) read-only for every `PENDING`, `APPLIED`, and `RESTORE_IN_PROGRESS` entry; record observed live state into `actual_post_state` without sending mutating commands.
4. For `RESTORE_IN_PROGRESS` entries, only mark `RESTORED` when live state equals `pre_state` AND `versionCode` equals `pre_version_code`; otherwise preserve evidence and transition to `CONFLICT_HALTED` (`CONFLICT_AMBIGUOUS_RESTORE`). Never promote `APPLIED` -> `RESTORED` solely because live state reverted without a recorded `RESTORE_IN_PROGRESS` intent.
5. Transition factual clean interruptions to `RECONCILED_PARTIAL`, then require explicit user confirmation to transition `RECONCILED_PARTIAL -> DRIFT_CHECK -> RESTORING` strictly on confirmed `APPLIED` entries whose `live_state == expected_post_state` and `versionCode == pre_version_code`, refusing any new `optimize` until closed as `VERIFIED` or reconciled terminal state.

## 5. Interrupted `optimize` Reconciliation Matrix (`WAL_INTENT_LOGGED` / `APPLYING` / `ABORTED_PARTIAL`)

When USB drops during `optimize` before the journal entry updates from `PENDING` or `ERROR` to `APPLIED`:

| Journal `status` | Live Package State (`--user $USER_ID`) | `live_version_code` vs `pre_version_code` | Reconciled State / Outcome | Allowed Next Step |
|---|---|---|---|---|
| `PENDING` / `ERROR` | `live_state == pre_state` | Same (`==`) | `NOT_APPLIED_SAFE` (no mutation committed to device) | Mark reconciled cleanly or re-confirm `optimize` after closing WAL |
| `PENDING` | `live_state == expected_post_state` | Same (`==`) | `RECONCILED_PARTIAL` (action took effect before ack; promote in diff to restore-eligible `APPLIED_INFERRED`) | User-confirmed `DRIFT_CHECK -> RESTORING` to revert back to `pre_state` |
| `ERROR` | `live_state == expected_post_state` | Any | `CONFLICT_AMBIGUOUS_OPTIMIZE` -> `CONFLICT_HALTED` (command returned error yet device changed) | Require explicit user inspection before any further mutation |
| `PENDING` / `ERROR` | Missing (`not-installed`), unexpected state, or drifted | Changed (`!=`) | `CONFLICT_HALTED` (`CONFLICT_OPTIMIZE_DRIFT` / `CONFLICT_MISSING_APK`) | Refuse auto-resume; emit diff and stop cleanly |
