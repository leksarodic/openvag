#ifndef OPENVAG_UDS_H
#define OPENVAG_UDS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint32_t code;
    uint8_t status;
} ov_uds_dtc_t;

size_t ov_uds_build(uint8_t *out, size_t cap, uint8_t sid, const uint8_t *params, size_t n);
size_t ov_uds_session(uint8_t *out, size_t cap, uint8_t session);
size_t ov_uds_tester_present(uint8_t *out, size_t cap);
size_t ov_uds_read_did(uint8_t *out, size_t cap, uint16_t did);
size_t ov_uds_read_dtc(uint8_t *out, size_t cap, uint8_t subfunction, uint8_t mask);
size_t ov_uds_clear_dtc(uint8_t *out, size_t cap, uint32_t group);
size_t ov_uds_ecu_reset(uint8_t *out, size_t cap, uint8_t mode);

int ov_uds_negative(const uint8_t *data, size_t len, uint8_t *sid, uint8_t *nrc);
int ov_uds_parse_did(const uint8_t *data, size_t len, uint16_t *did,
                     const uint8_t **value, size_t *value_len);
int ov_uds_parse_dtc(const uint8_t *data, size_t len, ov_uds_dtc_t *dtcs, size_t max_dtcs);

#ifdef __cplusplus
}
#endif

#endif
