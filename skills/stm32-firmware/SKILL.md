---
name: stm32-firmware
description: "Use when writing or auditing STM32 / ARM Cortex-M firmware with STM32CubeMX (.ioc), HAL/LL/CMSIS, ARM-GCC CMake, FreeRTOS NVIC priorities, clock trees, DMA (UART idle-line/SPI/ADC/CAN), or preserving USER CODE blocks. Not for ESP32, FPGA HDL, or physical power-rail wiring triage."
license: MIT-Custom
---

# STM32 firmware

## Lock the hardware identity

- Record MCU order code, package, board revision, Cortex-M core, oscillator,
  supply range, toolchain, CubeMX release and firmware package version.
- Never guess pinouts across MCU variants. Check package pin tables, alternate
  functions, board nets, jumpers and solder bridges. Reserve debug and boot pins.
- Never touch STM32 Option Bytes without explicit user confirmation for the
  exact device, operation and consequences. Exclude protection changes from
  routine troubleshooting. Require explicit approval before programming,
  erasing, resetting or driving hardware. Default to offline builds.
- Route power, battery and physical wiring uncertainty to `embedded-bringup`
  before energizing. Keep unverified pins and clocks unresolved.

## Audit configuration before editing

1. Analyze the active `.ioc`, including locked pins, RCC, NVIC, DMA requests,
   peripheral instances and selected project generator. Compare generated
   init code, startup vectors, linker script and actual board definition.
2. Trace oscillator through PLL, bus dividers, timer and peripheral clocks.
   Verify voltage scaling, Flash wait states, clock limits and pin conflicts.
3. If the IOC is missing, report what source or register definitions prove.
   Request the specific missing file or schematic before claims of parity.
4. Keep one owner per peripheral. Separate initialization, driver state,
   callbacks and application logic. Trace HAL state before mixing LL or
   CMSIS register writes. For bare metal check reserved bits and flag semantics.

Use [configuration and build](references/configuration-and-build.md) for
STM32CubeIDE, Keil MDK and ARM-GCC with CMake.

## Preserve generated sources

Keep every `/* USER CODE BEGIN */ ... /* USER CODE END */` region, including
its actual identifier, order and contents. Put new modules outside generated
files. Edit generated files only inside existing matching regions.
Before authorized CubeMX regeneration, inventory custom code and compare
the regenerated copy against the original. Stop on lost blocks or edits
outside scope. Never replace a working tree with unchecked generated output.

## Check runtime behavior

Use [DMA and interrupt checks](references/dma-and-interrupts.md) for
UART idle-line RX, SPI, I2C, ADC, FreeRTOS and Cortex-M4/M7 memory placement.
Keep IRQ work bounded. Verify `configMAX_SYSCALL_INTERRUPT_PRIORITY`,
buffer lifetime, cache coherency, error recovery and deadlines under load.
Test pure processing on the host before target integration.
Test low-power entry and wake with transfers active and idle.

## Report

Return IOC and source discrepancies, clock calculations, pin/resource map,
preserved regions, exact build configuration, warnings, map and memory margins.
Classify every claim across the seven verification tiers (`DESIGN_ONLY` -> `STATIC_ANALYSIS` -> `BUILD_VERIFIED` -> `UNIT_TEST_VERIFIED` -> `SIMULATION_VERIFIED` -> `SYNTHESIS_VERIFIED` -> `HARDWARE_VERIFIED`); compile success alone never proves peripheral bench timing (`HARDWARE_NOT_TESTED` unless measured).
Never claim hardware execution without a physical board. List untested peripherals and the capture needed to close each gap.
Redact identifiers and private data from logs and traces.
