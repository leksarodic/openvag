#include "ov_uds.h"

#include <string.h>

size_t ov_uds_build(uint8_t *out, size_t cap, uint8_t sid, const uint8_t *params, size_t n)
{
    if (!out || cap < n + 1u) {
        return 0;
    }
    out[0] = sid;
    if (n) {
        memcpy(&out[1], params, n);
    }
    return n + 1u;
}

size_t ov_uds_session(uint8_t *out, size_t cap, uint8_t session)
{
    return ov_uds_build(out, cap, 0x10, &session, 1);
}

size_t ov_uds_tester_present(uint8_t *out, size_t cap)
{
    uint8_t p = 0x00;
    return ov_uds_build(out, cap, 0x3E, &p, 1);
}

size_t ov_uds_read_did(uint8_t *out, size_t cap, uint16_t did)
{
    uint8_t p[2] = {(uint8_t)(did >> 8), (uint8_t)(did & 0xFFu)};
    return ov_uds_build(out, cap, 0x22, p, 2);
}

size_t ov_uds_read_dtc(uint8_t *out, size_t cap, uint8_t subfunction, uint8_t mask)
{
    uint8_t p[2] = {subfunction, mask};
    return ov_uds_build(out, cap, 0x19, p, 2);
}

size_t ov_uds_clear_dtc(uint8_t *out, size_t cap, uint32_t group)
{
    uint8_t p[4] = {(uint8_t)(group >> 16), (uint8_t)(group >> 8), (uint8_t)group, 0x00};
    return ov_uds_build(out, cap, 0x14, p, 3);
}

size_t ov_uds_ecu_reset(uint8_t *out, size_t cap, uint8_t mode)
{
    return ov_uds_build(out, cap, 0x11, &mode, 1);
}

int ov_uds_negative(const uint8_t *data, size_t len, uint8_t *sid, uint8_t *nrc)
{
    if (!data || len < 3 || data[0] != 0x7F) {
        return 0;
    }
    if (sid) {
        *sid = data[1];
    }
    if (nrc) {
        *nrc = data[2];
    }
    return 1;
}

int ov_uds_parse_did(const uint8_t *data, size_t len, uint16_t *did,
                     const uint8_t **value, size_t *value_len)
{
    if (!data || len < 3 || data[0] != 0x62) {
        return -1;
    }
    if (did) {
        *did = (uint16_t)(((uint16_t)data[1] << 8) | data[2]);
    }
    if (value) {
        *value = &data[3];
    }
    if (value_len) {
        *value_len = len - 3;
    }
    return 0;
}

int ov_uds_parse_dtc(const uint8_t *data, size_t len, ov_uds_dtc_t *dtcs, size_t max_dtcs)
{
    if (!data || len < 3 || data[0] != 0x59) {
        return -1;
    }
    uint8_t sub = data[1];
    if (sub == 0x01) {
        return 0; /* count-only response */
    }
    size_t count = 0;
    size_t i = 3;
    while (i + 4u <= len && count < max_dtcs) {
        dtcs[count].code = ((uint32_t)data[i] << 16) | ((uint32_t)data[i + 1] << 8) |
                           data[i + 2];
        dtcs[count].status = data[i + 3];
        count++;
        i += 4;
    }
    return (int)count;
}
