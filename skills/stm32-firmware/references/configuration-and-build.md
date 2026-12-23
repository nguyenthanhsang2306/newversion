# CubeMX configuration and build audit

## Trace the configuration

Start with the top-level build target. Match the IOC MCU name, package and
project name to the startup object, device macro, linker memory regions and
installed Cube package. For multiple IOC files identify the one used by the
target. Compare the configured clock source with the crystal or external
bypass on this PCB. Check HSE_VALUE, SysTick and the HAL time base separately.

```text
net | pad | AF/analog mode | IOC lock | PCB owner | reset state | conflict
source Hz | PLL divisors | SYSCLK | AHB/APB | kernel Hz | evidence
IRQ | vector | preemption priority | DMA request | callback | OS API
```

- Walk each pad in both directions. Check SWD, NRST, BOOT, external memory,
  ADC analog mode, pulls and shared timer channels. Check remap and DMAMUX
  against the exact reference manual. Resolve collisions before generation.
- Example for a family with this integer PLL topology only. With an 8 MHz
  source, M=8, N=336 and P=4, the VCO is 336 MHz and SYSCLK is 84 MHz.
  Q=7 would yield 48 MHz. Verify input and VCO limits, actual USB mux,
  tolerance, voltage range, Flash latency and bus maxima independently.
- If APB is 42 MHz and this timer uses a documented ×2 multiplier,
  edge-aligned PWM with PSC=83 and ARR=999 gives 84 MHz / 84 / 1000 = 1 kHz.
  Confirm TIMPRE, center alignment and repetition settings before reuse.
- ADC/DAC triggers need a conversion or settling budget shorter than the
  trigger period. Verify reference voltage, sample time and channel order.
  For CAN verify transceiver mode, termination evidence, kernel clock,
  prescaler, bit segments, sample point, bus-off recovery and loopback.
  For USB CDC verify the chosen clock, descriptors, endpoint allocation,
  enumeration, disconnect and bounded TX when the host stops reading.

## Regeneration gate

1. Preserve the original IOC, custom files and a snapshot of named regions
   keyed by file, label and occurrence. Flag unpaired markers or custom edits
   outside them before regeneration. Never silently discard those edits.
2. Use the existing generator version, firmware package and user-code retention
   setting. Regenerate only within authorized scope in an isolated copy.
3. Example insertion inside an existing region after peripheral initialization.

```c
/* USER CODE BEGIN 2 */
App_Start();
/* USER CODE END 2 */
```

4. Diff the IOC, each saved region, startup, linker, interrupt handlers,
   build lists and clock init. Explain every change. Reopen the IOC and
   check a second generation for unexpected drift before adoption.

## Build and inspect

For an existing CMake project with the shown toolchain file, a local example is

```text
cmake -S . -B build-check -DCMAKE_TOOLCHAIN_FILE=cmake/gcc-arm-none-eabi.cmake
cmake --build build-check
arm-none-eabi-size build-check/app.elf
```

Prefer project presets when present. Use the selected CubeIDE configuration
or Keil MDK target for those projects. Compare CPU/FPU, float ABI, defines,
startup, heap/stack, linker script or scatter file and optimization flags.
Check that each IRQ resolves to the intended handler, the vector table is
placed correctly and every region fits physical memory. Avoid double HAL init.

With authorized ST-Link/OpenOCD debugging, confirm probe, target and reset
policy before attaching. A halt can freeze safety logic. Capture fault PC,
LR, stacked context and available fault registers against matching symbols.
Inspect reset flags before clearing them. Keep device writes out of diagnosis.

Workflow concepts from REPO-12 CubeMX CMake and REPO-17 STM32 (MIT)
and REPO-18 embedded-stm32 (Apache-2.0).
