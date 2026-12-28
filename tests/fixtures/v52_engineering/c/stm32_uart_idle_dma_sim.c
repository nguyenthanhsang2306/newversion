#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

/* Simulated STM32 HAL_UARTEx_ReceiveToIdle_DMA circular buffer span computation. */
static size_t dma_rx_process(size_t buf_len, size_t *old_pos, size_t dma_pos, uint8_t *ring, uint8_t *out, size_t out_cap) {
    size_t pos = dma_pos % buf_len;
    size_t copied = 0u;
    if (pos == *old_pos) return 0u;
    if (pos > *old_pos) {
        size_t chunk = pos - *old_pos;
        for (size_t i = 0; i < chunk && copied < out_cap; i++) out[copied++] = ring[*old_pos + i];
    } else {
        size_t first = buf_len - *old_pos;
        for (size_t i = 0; i < first && copied < out_cap; i++) out[copied++] = ring[*old_pos + i];
        for (size_t i = 0; i < pos && copied < out_cap; i++) out[copied++] = ring[i];
    }
    *old_pos = pos;
    return copied;
}

int main(void) {
    uint8_t ring[8] = {'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'};
    uint8_t out[16] = {0};
    size_t old_pos = 2u;
    /* Wrap from idx 2 -> 6 -> 1 (crosses buffer boundary) */
    size_t n1 = dma_rx_process(8u, &old_pos, 6u, ring, out, sizeof(out));
    assert(n1 == 4u && old_pos == 6u && out[0] == 'C' && out[3] == 'F');
    size_t n2 = dma_rx_process(8u, &old_pos, 1u, ring, out, sizeof(out));
    assert(n2 == 3u && old_pos == 1u && out[0] == 'G' && out[1] == 'H' && out[2] == 'A');
    assert(dma_rx_process(8u, &old_pos, 1u, ring, out, sizeof(out)) == 0u);
    printf("TEST_PASS:stm32_uart_idle_dma_sim:wrap_ok\n");
    return 0;
}
