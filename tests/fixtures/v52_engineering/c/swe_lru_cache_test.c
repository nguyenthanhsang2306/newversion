#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

/* Bounded LEB128 varint (with 10th-byte overflow guard) + genuine 2-slot LRU eviction check. */
static size_t encode_uvarint(uint64_t v, uint8_t *dst, size_t cap) {
    size_t n = 0u;
    do {
        if (n >= cap) return 0u;
        uint8_t b = (uint8_t)(v & 0x7Fu);
        v >>= 7;
        if (v != 0u) b |= 0x80u;
        dst[n++] = b;
    } while (v != 0u);
    return n;
}

static size_t decode_uvarint(const uint8_t *src, size_t len, uint64_t *out) {
    uint64_t acc = 0u;
    unsigned shift = 0u;
    for (size_t i = 0; i < len && i < 10u; i++) {
        uint8_t b = src[i];
        if (i == 9u && b > 0x01u) return 0u; /* rejects 10th-byte uint64 overflow and bit7 continuation */
        acc |= (uint64_t)(b & 0x7Fu) << shift;
        if ((b & 0x80u) == 0u) {
            *out = acc;
            return i + 1u;
        }
        shift += 7u;
    }
    return 0u;
}

typedef struct { int key[2]; int val[2]; int used[2]; int lru_idx; } Lru2;
static void lru2_put(Lru2 *c, int k, int v) {
    for (int i = 0; i < 2; i++) {
        if (c->used[i] && c->key[i] == k) { c->val[i] = v; c->lru_idx = 1 - i; return; }
    }
    int slot = !c->used[0] ? 0 : (!c->used[1] ? 1 : c->lru_idx);
    c->key[slot] = k; c->val[slot] = v; c->used[slot] = 1; c->lru_idx = 1 - slot;
}
static int lru2_get(Lru2 *c, int k, int *out) {
    for (int i = 0; i < 2; i++) {
        if (c->used[i] && c->key[i] == k) { *out = c->val[i]; c->lru_idx = 1 - i; return 1; }
    }
    return 0;
}

int main(void) {
    uint8_t buf[16];
    uint64_t vals[] = {0u, 127u, 128u, 16384u, 0xFFFFFFFFu, UINT64_MAX};
    for (size_t i = 0; i < sizeof(vals) / sizeof(vals[0]); i++) {
        size_t enc = encode_uvarint(vals[i], buf, sizeof(buf));
        assert(enc > 0u);
        uint64_t dec = 0u;
        assert(decode_uvarint(buf, enc, &dec) == enc && dec == vals[i]);
    }
    /* Overflowing 10th byte (0x02 > 0x01) must fail safely */
    uint8_t ovf10[10] = {0x80u,0x80u,0x80u,0x80u,0x80u,0x80u,0x80u,0x80u,0x80u,0x02u};
    uint64_t tmp = 0u;
    assert(decode_uvarint(ovf10, 10u, &tmp) == 0u);
    /* Verify genuine LRU eviction order: put(1), put(2), get(1) makes key 2 LRU, put(3) evicts 2 */
    Lru2 cache = {{0}, {0}, {0}, 0};
    int v = 0;
    lru2_put(&cache, 1, 10); lru2_put(&cache, 2, 20);
    assert(lru2_get(&cache, 1, &v) == 1 && v == 10);
    lru2_put(&cache, 3, 30);
    assert(lru2_get(&cache, 2, &v) == 0 && lru2_get(&cache, 1, &v) == 1 && lru2_get(&cache, 3, &v) == 1);
    printf("TEST_PASS:swe_lru_cache_test:6\n");
    return 0;
}
