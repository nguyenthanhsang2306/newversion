---
name: sim-to-real-edge-ai
description: "Use as primary for end-to-end quantized edge-AI/TinyML system design (INT8/INT4/QAT), model export (ONNX/TFLite Micro/ESP-DL/STM32Cube.AI/CMSIS-NN), and cross-platform latency/parity evaluation vs simulation or RTL. Not for general server training or raw pin bring-up."
license: MIT-Custom
---

# Sim-to-real control and edge AI

## Separate roles and evidence

Identify board, sensor, actuator, sampling period, controller, runtime
and model revision. State which controller actually runs at each stage.
Keep simulated PPO balancing separate from real Cascade PID locomotion.
Tag results `[Simulated]` or `[Real-Measured]`. Label estimates explicitly.
No transfer of timing, electrical or stability claims across boards.

## Model the physical gap

1. Use measured system identification for motor deadband, gain, inertia,
   voltage sag, friction, sensor bias, delay and load. State unknown ranges.
2. Keep Domain Randomization independent of firmware compensation.
   Sample `deadband_range`, `km_scale_range`, `latency_steps_range` and
   `imu_bias_std` separately from fixed `DEADBAND` and `RAMP` settings.
3. Test long rollouts, offset drift, saturation and bounded integral
   correction. Freeze integration at large tilt and reset on state changes.
4. Use [system ID and hardware checks](references/sim-to-real-and-export-checklist.md)
   for staged tests, chip-specific profiling and six-layer fault isolation.

## Gate model-bearing exports

Pin checkpoint SHA-256, training settings, input preprocessing, output
semantics, converter and generated artifact. Require `verify_export.py`
before flashing any model. Compare identical randomized and edge vectors
with maximum absolute FP32 error < 1e-5 or fixed-point error of 0 LSB
against the matching reference. Block export on any mismatch.
Classical PID-only firmware skips neural parity checks and retains all
sensor, controller, safety and timing checks.

Use [TinyML deployment](references/tinyml-deployment.md) for INT8/INT4,
QAT, runtime constraints, RAM budgets and camera or audio deadlines; for hybrid PID + Deep RL (PPO/MuJoCo) hardware deployment, see [PID + Deep RL hardware checklist](references/pid-deeprl-mujoco-to-embedded.md).
Keep task accuracy separate from bit parity. Never quietly fall back to
float or change calibration to make a comparison pass.

## Five stages

1. **Simulation** — record seeds, model assumptions and rollout envelope.
2. **Compile** — verify the exact target with strict warnings such as
   `-Wall -Wextra -Werror` and inspect the map.
3. **Flash** — require explicit execution approval, confirmed board, port,
   safe power and passed export gate. Verify boot banner and controller mode.
4. **Per-block test** — measure one sensor, actuator or inference path in
   isolation. Keep motion disabled until its own safety checks pass.
5. **System run** — require measured closed-loop telemetry, timing and
   fail-safe behavior. Stop on missed safety deadlines or uncertain wiring.

Route physical bring-up to `embedded-bringup` and SDK work to the relevant
firmware skill. Keep assets and sensor recordings local. Return a stage
ledger with commands, evidence, limits, unresolved gaps and rollback mode.
If the checkpoint, device or runtime is missing, stop claims at the last
verified stage and name the needed artifact. Classify claims using the
canonical 7-tier ladder (`DESIGN_ONLY` -> `STATIC_ANALYSIS` -> `BUILD_VERIFIED`
-> `UNIT_TEST_VERIFIED` -> `SIMULATION_VERIFIED` -> `SYNTHESIS_VERIFIED` ->
`HARDWARE_VERIFIED`) while noting `ASSUMPTION`/`DATASHEET_VERIFIED` provenance
and STA timing closure (`HARDWARE_NOT_TESTED` unless measured on a physical board).
