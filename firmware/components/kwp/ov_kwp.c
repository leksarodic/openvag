#include "ov_kwp.h"

#include <math.h>
#include <string.h>

size_t ov_kwp_build(uint8_t *out, size_t cap, uint8_t sid, const uint8_t *params, size_t n)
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

size_t ov_kwp_build_session(uint8_t *out, size_t cap, uint8_t session)
{
    uint8_t p = session;
    return ov_kwp_build(out, cap, 0x10, &p, 1);
}

size_t ov_kwp_build_read_local(uint8_t *out, size_t cap, uint8_t group)
{
    uint8_t p = group;
    return ov_kwp_build(out, cap, 0x21, &p, 1);
}

size_t ov_kwp_build_read_dtc(uint8_t *out, size_t cap)
{
    const uint8_t p[3] = {0x02, 0xFF, 0x00}; /* stored DTCs, all groups */
    return ov_kwp_build(out, cap, 0x18, p, sizeof(p));
}

size_t ov_kwp_build_clear_dtc(uint8_t *out, size_t cap)
{
    const uint8_t p[2] = {0xFF, 0x00};
    return ov_kwp_build(out, cap, 0x14, p, sizeof(p));
}

size_t ov_kwp_build_ident(uint8_t *out, size_t cap, uint8_t option)
{
    uint8_t p = option;
    return ov_kwp_build(out, cap, 0x1A, &p, 1);
}

size_t ov_kwp_build_tester_present(uint8_t *out, size_t cap)
{
    uint8_t p = 0x00;
    return ov_kwp_build(out, cap, 0x3E, &p, 1);
}

int ov_kwp_negative(const uint8_t *data, size_t len, uint8_t *nrc)
{
    if (!data || len < 3 || data[0] != 0x7F) {
        return 0;
    }
    if (nrc) {
        *nrc = data[2];
    }
    return 1;
}

int ov_kwp_parse_measuring(const uint8_t *data, size_t len, uint8_t *group,
                           ov_kwp_value_t *values, size_t max_values)
{
    if (!data || len < 2 || data[0] != 0x61 || !values) {
        return -1;
    }
    size_t n = (len - 2) / 3;
    if (n > max_values) {
        n = max_values;
    }
    if (group) {
        *group = data[1];
    }
    for (size_t i = 0; i < n; i++) {
        values[i].formula = data[2 + i * 3];
        values[i].a = data[3 + i * 3];
        values[i].b = data[4 + i * 3];
    }
    return (int)n;
}

int ov_kwp_parse_dtc(const uint8_t *data, size_t len, ov_kwp_dtc_t *dtcs, size_t max_dtcs)
{
    if (!data || len < 2 || data[0] != 0x58 || !dtcs) {
        return -1;
    }
    size_t count = data[1];
    if (count > max_dtcs) {
        count = max_dtcs;
    }
    if (len < 2 + count * 3u) {
        return -2;
    }
    for (size_t i = 0; i < count; i++) {
        dtcs[i].code = (uint16_t)(((uint16_t)data[2 + i * 3] << 8) | data[3 + i * 3]);
        dtcs[i].status = data[4 + i * 3];
    }
    return (int)count;
}

int ov_kwp_parse_ident(const uint8_t *data, size_t len, uint8_t *option,
                       const uint8_t **payload, size_t *payload_len)
{
    if (!data || len < 2 || data[0] != 0x5A) {
        return -1;
    }
    if (option) {
        *option = data[1];
    }
    if (payload) {
        *payload = &data[2];
    }
    if (payload_len) {
        *payload_len = len - 2;
    }
    return 0;
}

bool ov_kwp_decode(uint8_t formula, uint8_t a, uint8_t b, double *value,
                   const char **unit, bool *raw)
{
    if (value) {
        *value = 0;
    }
    if (unit) {
        *unit = "";
    }
    if (raw) {
        *raw = false;
    }
    if (formula == 0x25) {
        return false;
    }
    double v = 0;
    const char *u = "";
    switch (formula) {
    case 0x01: v = a * b / 5.0; u = "rpm"; break;
    case 0x06: v = a * b / 1000.0; u = "V"; break;
    case 0x07: v = 0.01 * a * b; u = "km/h"; break;
    case 0x12: v = a * b / 25.0; u = "mbar"; break;
    case 0x14: v = a * b / 128.0 - 1.0; u = "%"; break;
    case 0x15: v = a * b / 1000.0; u = "V"; break;
    case 0x1A: v = (double)b - (double)a; u = "degC"; break;
    case 0x21: v = (a == 0) ? 0 : (100.0 * b / a); u = "%"; break;
    case 0x22: v = (b - 128) * 0.01 * a; u = "kW"; break;
    case 0x23: v = a * b / 100.0; u = "l/h"; break;
    case 0x27: v = a * b / 256.0; u = "mg/stk"; break;
    case 0x31: v = a * b / 40.0; u = "mg/stk"; break;
    case 0x36: v = (double)(a * 256 + b); u = "count"; break;
    case 0x37: v = a * b / 200.0; u = "s"; break;
    default:
        v = (double)(a * 256 + b);
        u = "raw";
        if (raw) {
            *raw = true;
        }
        break;
    }
    if (value) {
        *value = v;
    }
    if (unit) {
        *unit = u;
    }
    return true;
}
