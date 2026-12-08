#include "ov_kline.h"

#include <string.h>

uint8_t ov_kline_checksum(const uint8_t *data, size_t len)
{
    uint8_t sum = 0;
    for (size_t i = 0; i < len; i++) {
        sum = (uint8_t)(sum + data[i]);
    }
    return sum;
}

size_t ov_kline_build_kwp(uint8_t *out, size_t cap, uint8_t target, uint8_t source,
                          const uint8_t *data, size_t len)
{
    if (!out || len > OV_KLINE_MAX_DATA || cap < len + 4u) {
        return 0;
    }
    out[0] = (uint8_t)(0x80u | (uint8_t)len);
    out[1] = target;
    out[2] = source;
    if (len) {
        memcpy(&out[3], data, len);
    }
    out[3 + len] = ov_kline_checksum(out, 3 + len);
    return len + 4u;
}

bool ov_kline_verify_kwp(const uint8_t *frame, size_t len)
{
    if (!frame || len < 4) {
        return false;
    }
    if ((frame[0] & 0x80u) == 0) {
        return false;
    }
    size_t data_len = frame[0] & 0x3Fu;
    if (len != data_len + 4u) {
        return false;
    }
    return ov_kline_checksum(frame, len - 1u) == frame[len - 1u];
}
