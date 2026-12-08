#ifndef OPENVAG_KWP_H
#define OPENVAG_KWP_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OV_KWP_MAX_VALUES 8
#define OV_KWP_MAX_DTCS 64

typedef struct {
    uint8_t formula;
    uint8_t a;
    uint8_t b;
} ov_kwp_value_t;

typedef struct {
    uint16_t code;
    uint8_t status;
} ov_kwp_dtc_t;

size_t ov_kwp_build(uint8_t *out, size_t cap, uint8_t sid, const uint8_t *params, size_t n);
size_t ov_kwp_build_session(uint8_t *out, size_t cap, uint8_t session);
size_t ov_kwp_build_read_local(uint8_t *out, size_t cap, uint8_t group);
size_t ov_kwp_build_read_dtc(uint8_t *out, size_t cap);
size_t ov_kwp_build_clear_dtc(uint8_t *out, size_t cap);
size_t ov_kwp_build_ident(uint8_t *out, size_t cap, uint8_t option);
size_t ov_kwp_build_tester_present(uint8_t *out, size_t cap);

int ov_kwp_negative(const uint8_t *data, size_t len, uint8_t *nrc);
int ov_kwp_parse_measuring(const uint8_t *data, size_t len, uint8_t *group,
                           ov_kwp_value_t *values, size_t max_values);
int ov_kwp_parse_dtc(const uint8_t *data, size_t len, ov_kwp_dtc_t *dtcs, size_t max_dtcs);
int ov_kwp_parse_ident(const uint8_t *data, size_t len, uint8_t *option,
                       const uint8_t **payload, size_t *payload_len);

/* Decode a VAG measuring-block value. Returns false for inactive/unknown formula. */
bool ov_kwp_decode(uint8_t formula, uint8_t a, uint8_t b, double *value,
                   const char **unit, bool *raw);

#ifdef __cplusplus
}
#endif

#endif
