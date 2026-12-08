#ifndef OPENVAG_KLINE_H
#define OPENVAG_KLINE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OV_KLINE_MAX_DATA 63u

uint8_t ov_kline_checksum(const uint8_t *data, size_t len);
size_t ov_kline_build_kwp(uint8_t *out, size_t cap, uint8_t target, uint8_t source,
                          const uint8_t *data, size_t len);
bool ov_kline_verify_kwp(const uint8_t *frame, size_t len);

#ifdef __cplusplus
}
#endif

#endif
