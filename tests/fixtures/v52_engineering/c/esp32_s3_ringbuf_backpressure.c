#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define RING_CAP 3
typedef struct {
    int slots[RING_CAP];
    size_t head;
    size_t tail;
    size_t count;
    size_t dropped_oldest;
} fb_ring_t;

static void ring_push_drop_oldest(fb_ring_t *r, int frame_id) {
    if (r->count == RING_CAP) {
        r->head = (r->head + 1u) % RING_CAP;
        r->count--;
        r->dropped_oldest++;
    }
    r->slots[r->tail] = frame_id;
    r->tail = (r->tail + 1u) % RING_CAP;
    r->count++;
}

static int ring_pop(fb_ring_t *r, int *out_id) {
    if (r->count == 0u) return 0;
    *out_id = r->slots[r->head];
    r->head = (r->head + 1u) % RING_CAP;
    r->count--;
    return 1;
}

int main(void) {
    fb_ring_t q;
    memset(&q, 0, sizeof(q));
    int out = -1;
    assert(ring_pop(&q, &out) == 0);
    for (int f = 1; f <= 5; f++) {
        ring_push_drop_oldest(&q, f);
    }
    assert(q.count == RING_CAP);
    assert(q.dropped_oldest == 2u);
    assert(ring_pop(&q, &out) == 1 && out == 3);
    assert(ring_pop(&q, &out) == 1 && out == 4);
    assert(ring_pop(&q, &out) == 1 && out == 5);
    assert(ring_pop(&q, &out) == 0);
    printf("TEST_PASS:esp32_s3_ringbuf_backpressure:dropped=%u\n", (unsigned)q.dropped_oldest);
    return 0;
}
