# Hybrid PID + Deep RL (PPO / MuJoCo) to Embedded Hardware Bridge

Checklist for translating continuous-control RL policies (e.g., PPO trained in MuJoCo / Isaac / PyBullet) paired with low-level PID loops onto deterministic embedded targets (`sim-to-real-edge-ai`).

## 1. Control Architecture Ownership & Interface Contract

Document **who owns each loop** at every frequency tier:
- **Outer RL Policy Loop (e.g., `20–100 Hz`):** Outputs either setpoints/residuals (`delta_angle`, `v_cmd`, `torque_ff`) or gain schedule deltas; **must declare exact units** (rad, m/s, N*m), clipping bounds, and NaN/timeout fallback behavior.
- **Inner Classical PID / Safety Loop (e.g., `250–1000 Hz`):** Runs on timer/RTOS interrupt, enforces hard actuator limits, anti-windup (conditional integration freeze when saturated or tilted past threshold), and **runs identically when the outer RL policy stalls or faults**!
- **Never conflate** pure-RL MuJoCo torque control (`[Simulated]`) with outer-RL + inner-PID physical hardware runs (`[Real-Measured]`) in tables or charts.

## 2. Observation, Scaling & Action Parity Gate

Verify **bit/numeric parity** between the MuJoCo Python environment wrapper and the embedded C/C++ inference harness on identical recorded rollout traces:

1. **Observation Vector Exact Order & Units:** Lock schema (`[pitch_rad, pitch_rate_rads, wheel_vel_rads, ...]`), sensor frame axes (NED vs ENU, IMU mounting rotation), and zero-bias calibration offsets.
2. **RunningMeanStd / Normalization Statistics Freezing:** Export frozen training observation `mean` and `std` (with exact epsilon `sqrt(var + eps)` and clip range `[-10, 10]`) alongside the policy weights SHA-256. Never forget normalization — unnormalized observations produce garbage actions immediately on deployment.
3. **Action Mapping Parity:** Verify exact order of `tanh`/clip, scale, bias, and rate-limiter between simulator step and embedded actuator PWM/current command.
4. **Deterministic Export Gate:** Compare `N >= 100` pseudo-random + recorded MuJoCo trajectory observations between PyTorch/JAX checkpoint and exported ONNX/TFLite/C-float/INT8 runtime: require `max_abs_err < 1e-5` (FP32) or documented bounded quantization tolerance (never skip parity check when changing activation or quant scheme!).

## 3. Sim-to-Real Dynamics & Timing Gap Matrix

| Physical Factor | MuJoCo Simulation Setting | Embedded Real-World Reality | Mandatory Hardware Gate |
|---|---|---|---|
| **Loop Period & Jitter** | Fixed step `dt` (`0.01s`), zero compute delay | Inference WCET + I2C/SPI read + CAN/PWM latency + jitter | Profile actual worst-case execution time (WCET) & DMA/ISR jitter on target MCU with oscilloscopes/DWT cycle counter |
| **Control Delay** | Often 0 steps unless explicitly delayed | `1–3` control ticks sensor-to-actuator lag | Add randomized transport delay in MuJoCo domain randomization + measure step-response lag on physical rig |
| **Actuator Deadband & Saturation** | Linear torque unless modeled | Motor deadband, gear backlash, battery voltage sag | Run static deadband ID test on real motor + clip/compensate outside policy; test low-battery droop |
| **Sensor Noise & Vibration** | Gaussian noise (often too clean) | Structural resonance, PWM switching EMI, gyro bias drift | Measure stationary IMU spectrum (`PSD`); match low-pass filter cutoff phase lag in sim |
| **Safety Envelope & E-Stop** | Episode terminates cleanly in software | Tipping breaks hardware / LiPo fire hazard | Implement hardware E-stop, tilt cut-off, watchdog heartbeat from RL thread, and safe zero-torque / damped-PID fallback |

## 4. Progressive Hardware Bring-Up Stages (Zero Skipping)

1. **`[Simulated]` MuJoCo Domain-Randomized Rollout:** Sweep mass (`±20%`), CoM shift, friction, actuator gain/deadband, `1–3` tick delay, and verify fallback PID stability under policy dropout.
2. **`[Compiled]` / `HITL` (Hardware-in-the-Loop) / Bench Inference:** Measure embedded inference WCET, stack/arena peak RAM, and parity against Python vectors (`< 1e-5` FP32 or bounded INT8 error) with **motors mechanically uncoupled/powered off**.
3. **Tethered / Wheel-Off Bench Safety Check:** Verify inner PID direction, sign conventions, IMU polarity, rate-limiter, and tilt kill-switch with physical rig suspended or current-limited.
4. **`[Hardware verified]` Free/Closed-Loop Run:** Log high-rate onboard telemetry (`pitch`, `target`, `rl_out`, `pwm`, `loop_us`) for reproducibility; report real runs honestly with hardware limits and never transfer tuning claims across different robots/motors without re-identification.
