#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

/* Simulated STM32 HAL_UARTEx_ReceiveToIdle_DMA circular buffer span with full-wrap & short-output protection. */
static size_t dma_rx_process(
    size_t buf_len, size_t *old_pos, size_t dma_pos,
    int full_wrap_event, const uint8_t *ring, uint8_t *out, size_t out_cap
) {
    if (buf_len == 0u || out_cap == 0u) return 0u;
    size_t pos = dma_pos % buf_len;
    size_t total = 0u;
    if (pos == *old_pos) {
        if (!full_wrap_event) return 0u;
        total = buf_len;
    } else if (pos > *old_pos) {
        total = pos - *old_pos;
    } else {
        total = (buf_len - *old_pos) + pos;
    }
    size_t to_copy = total < out_cap ? total : out_cap;
    for (size_t i = 0u; i < to_copy; i++) {
        out[i] = ring[(*old_pos + i) % buf_len];
    }
    *old_pos = (*old_pos + to_copy) % buf_len; /* never advances past uncopied bytes */
    return to_copy;
}

int main(void) {
    uint8_t ring[8] = {'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'};
    uint8_t out[16] = {0};
    size_t old_pos = 2u;
    size_t n1 = dma_rx_process(8u, &old_pos, 6u, 0, ring, out, sizeof(out));
    assert(n1 == 4u && old_pos == 6u && out[0] == 'C' && out[3] == 'F');
    size_t n2 = dma_rx_process(8u, &old_pos, 1u, 0, ring, out, sizeof(out));
    assert(n2 == 3u && old_pos == 1u && out[0] == 'G' && out[1] == 'H' && out[2] == 'A');
    /* Full wrap dma_pos==old_pos with full_wrap_event=1 copies entire ring cleanly */
    old_pos = 0u;
    size_t n_wrap = dma_rx_process(8u, &old_pos, 8u, 1, ring, out, 8u);
    assert(n_wrap == 8u && old_pos == 0u && out[0] == 'A' && out[7] == 'H');
    /* Short output capacity only advances old_pos by actual copied count */
    size_t n_short = dma_rx_process(8u, &old_pos, 5u, 0, ring, out, 2u);
    assert(n_short == 2u && old_pos == 2u && out[0] == 'A' && out[1] == 'B');
    /* Zero output capacity leaves old_pos untouched */
    assert(dma_rx_process(8u, &old_pos, 5u, 0, ring, out, 0u) == 0u && old_pos == 2u);
    printf("TEST_PASS:stm32_uart_idle_dma_sim:wrap_ok\n");
    return 0;
}
