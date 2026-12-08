#ifndef OPENVAG_SHA256_H
#define OPENVAG_SHA256_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t data[64];
    size_t datalen;
} ov_sha256_ctx_t;

void ov_sha256_init(ov_sha256_ctx_t *ctx);
void ov_sha256_update(ov_sha256_ctx_t *ctx, const uint8_t *data, size_t len);
void ov_sha256_final(ov_sha256_ctx_t *ctx, uint8_t out[32]);

#ifdef __cplusplus
}
#endif

#endif
