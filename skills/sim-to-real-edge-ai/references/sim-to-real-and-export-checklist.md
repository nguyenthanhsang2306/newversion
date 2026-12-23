# System identification and staged hardware evidence

## Separate plant variables from compensation

| Factor | Measurement and model | Stress test |
|---|---|---|
| Deadband and friction | Measure per direction and wheel with an approved restrained PWM sweep. Fit breakaway and running friction separately, including a smooth Stribeck transition if justified. | Sample physical deadband independently of fixed DEAD compensation. Check stick-slip near zero. |
| Motor response | Log PWM, supply voltage, speed and timestamps. Estimate gain $K_m$, inertia $J$ when identifiable, time constant $\tau$ and speed damping/back-EMF. | Vary load, gain and battery sag. Check saturation and residuals on held-out runs. |
| Delay and bias | Time-stamp acquisition, filtering and actuation. Measure stationary IMU bias and floor slope. | Try measured delay tails and illustrative 1–2 tick delays. Roll out 10–30 s to expose slow drift. |
| Static offset | Bound integral position error. Clamp for anti-windup, freeze beyond safe tilt, reset on disarm. | Vary center of gravity and check recovery without windup. |

Keep fitted ranges, confidence, units, seeds and held-out trajectories.
Do not infer inertia from a single steady speed. If no logs exist, mark
ranges provisional and keep results simulated. Compare the same controller
with and without randomization on identical evaluation seeds.

For model exports use the [parity gate](tinyml-deployment.md) before flashing.
Record checkpoint SHA-256, generated flags and actual controller mode on boot.

## Profile the actual target

- Cortex-M3/M4/M7/M33 — check DWT availability, access and enablement first.
  Record clock and optimization (`-O2` or `-O3`), prevent dead-code elimination
  and measure timer overhead. Example for an enabled, free-running counter.

```c
uint32_t t0 = DWT->CYCCNT;
Policy_Step(&ctrl, state);
volatile uint32_t cycles = DWT->CYCCNT - t0;
```

  Unsigned subtraction covers a single crossing of wrap for intervals shorter
  than a counter period. Convert with the measured counter frequency.
- Cortex-M0/M0+ or AVR — use a verified free-running `TIMx->CNT` or `TCNT1`
  with prescaler and wrap accounted for, or measure an approved spare GPIO
  pulse on a logic analyzer. Do not assume DWT.
- ESP32/S3 Xtensa or C3/C6 RISC-V — use `esp_cpu_get_cycle_count()` for
  a same-core kernel at known frequency or `esp_timer_get_time()` for task
  elapsed microseconds. Distinguish ISR time, migration and Wi-Fi/BLE jitter.
- With `--specs=nano.specs` prefer scaled integer logs with checked `lroundf`
  over `snprintf("%f")`. Bound every I2C wait against motor EMI. Confine
  edits to CubeMX-generated files to named USER CODE regions.

## Six-layer isolation, in order

1. Power and ground — verify rail sag, battery safety, driver jumper mode
   and common ground where required. Stop before power on missing evidence.
2. Wiring and buses — verify crossed UART, Nucleo solder bridges, pull-ups,
   SPI CS polarity and filtering. A UNO test cannot validate S3 at 40 MHz.
3. Sensor and encoder signs — with motors off, tilt forward repeatedly over
   30 s. Compare gyro rate and angle derivative signs during motion in one
   coordinate frame. Roll wheels forward by hand and verify left/right
   encoder conventions. Never flip a sign dynamically during balance.
4. Open-loop actuator — only with approved safe restraint, wheels clear,
   emergency stop available and current limits verified, check each wheel
   and direction incrementally for deadband, binding or H-bridge failure.
5. ISR and concurrency — verify volatile visibility and atomic transfer of
   shared state. Test `tim_pending` for lost ticks. Use nonblocking telemetry.
   For a 5 ms requirement demand zero overruns and report measured duration.
6. State machine and control law — test release jitter at arming, immediate
   standby at fall angle, stale-sensor cutoff and braking integral reset.
   Revert to a known safe disabled state on any unsafe transition.

```text
Stage | board/firmware | controller | workload and duration | source tag
deadline | p50/p95/max | overruns | observed fault | safe fallback | next test
```
