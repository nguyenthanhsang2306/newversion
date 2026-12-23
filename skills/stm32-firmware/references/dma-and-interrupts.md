# DMA, interrupt and real-time checks

## NVIC and FreeRTOS

- Read implemented priority bits, grouping and port config. On typical
  BASEPRI Cortex-M ports a lower numeric priority means higher urgency.
  Compare logical NVIC values with the unshifted library limit. Compare
  encoded values with configMAX_SYSCALL_INTERRUPT_PRIORITY. Never shift twice.
- Example with four priority bits, all preemption, library threshold 5
  and encoded threshold 0x50. Logical 4 cannot call the kernel. Logical
  5 through 15 may use allowed FromISR APIs. Verify the port, nonzero
  threshold, PendSV/SysTick priorities and runtime assertions.
- Check both UART and DMA IRQs. Use ISR-safe notification and request a
  context switch when required. Keep callbacks nonblocking and dispatch
  parsing to a task. Verify ISR-shared access with atomics or a suitable
  critical section. Volatile alone does not guarantee synchronization.

## Receive-to-idle example

Confirm the installed HAL supports `HAL_UARTEx_ReceiveToIdle_DMA` and inspect
its event callback semantics. For a circular byte buffer of N=256, enable DMA
and UART interrupt paths. Arm once after initialization. Handle half-transfer,
transfer-complete and idle callbacks as producer progress, not packet framing.

```text
Example when Size is an exclusive end position in 1..N
old = 240, Size = 12  -> publish [240,256) then [0,12)
old = 12,  Size = 12  -> duplicate if no full lap occurred
old = 240, Size = 256 -> publish [240,256), cursor becomes 0
```

Serialize callbacks, account for event order, wrap epochs and missed laps.
Use one coherent producer snapshot and a monotonic consumed count. Detect
overrun explicitly. A modulo index alone cannot distinguish full from empty.
Copy stable spans into a bounded queue or guarantee consumption before DMA
reuse. For normal DMA rearm after end-of-reception per HAL, covering the gap.
Define a recovery path for UART overrun, framing error, failed start and
queue overflow. Count drops and resynchronize on a validated frame boundary.

At 115200 baud 8N1 the peak is 11520 bytes/s. Half of 256 bytes lasts about
11.1 ms. Bound IRQ masking, dispatch and copy below that interval with margin.
Replay split frames, idle at wrap, simultaneous HT/idle, back-to-back blocks,
consumer delay, noise and recovery. Check byte order, counts and checksums.

## Memory ownership and other streams

1. Check the bus matrix and linker map for DMA reachability. Some TCM banks
   are inaccessible to particular engines. Verify actual cache features on
   M4 and M7. Never assume all variants share the same memory topology.
2. With a noncoherent D-Cache use dedicated cache-line-aligned buffers,
   padding to full lines. For TX clean before DMA reads. For RX prepare
   clean/invalid lines before handoff, invalidate completed lines before
   CPU reads and avoid CPU access during DMA ownership. Apply target barriers.
   Never invalidate neighboring dirty data. For partial circular spans use
   isolated complete blocks or an appropriate noncacheable MPU region.
3. SPI needs bounded CS hold through true bus completion. I2C needs STOP,
   NACK and timeout recovery. ADC circular DMA needs channel-aligned halves,
   correct transfer widths and a processing deadline per half.
4. For CMSIS-DSP verify sample layout, Q format, saturation and reference
   vectors. For STM32Cube.AI inspect activation/scratch placement and compare
   outputs and cycle counts against fixed host vectors.
5. Before low power quiesce transfers and select a wake source. On wake
   restore clocks, time base and peripherals in order. Measure wake latency,
   missed samples and current against the intended mode.
