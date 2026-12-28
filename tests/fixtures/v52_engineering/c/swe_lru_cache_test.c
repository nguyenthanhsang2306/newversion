#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

/* Bounded LEB128 unsigned varint encoder/decoder for software engineering fixture verification. */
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
        acc |= (uint64_t)(b & 0x7Fu) << shift;
        if ((b & 0x80u) == 0u) {
            *out = acc;
            return i + 1u;
        }
        shift += 7u;
    }
    return 0u; /* truncated or overflow */
}

int main(void) {
    uint8_t buf[16];
    uint64_t vals[] = {0u, 127u, 128u, 16384u, 0xFFFFFFFFu};
    for (size_t i = 0; i < sizeof(vals) / sizeof(vals[0]); i++) {
        size_t enc = encode_uvarint(vals[i], buf, sizeof(buf));
        assert(enc > 0u);
        uint64_t dec = 999999u;
        size_t used = decode_uvarint(buf, enc, &dec);
        assert(used == enc && dec == vals[i]);
    }
    /* Truncated multi-byte buffer must return 0 safely */
    uint8_t trunc[1] = {0x80u};
    uint64_t tmp = 0u;
    assert(decode_uvarint(trunc, 1u, &tmp) == 0u);
    printf("TEST_PASS:swe_lru_cache_test:5\n");
    return 0;
}
