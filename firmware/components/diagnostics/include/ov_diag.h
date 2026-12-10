#ifndef OPENVAG_DIAG_H
#define OPENVAG_DIAG_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"
#include "ov_isotp.h"
#include "ov_tp20.h"

#ifdef __cplusplus
extern "C" {
#endif

#define OV_DIAG_MAX_SESSIONS 4

typedef enum {
    OV_DIAG_PROTO_TP20_KWP = 1,
    OV_DIAG_PROTO_ISOTP_UDS = 2,
} ov_diag_proto_t;

esp_err_t ov_diag_init(void);
int ov_diag_open(uint8_t address, uint8_t proto, uint32_t tx_id, uint32_t rx_id,
                 uint32_t timeout_ms);
int ov_diag_request(int handle, const uint8_t *req, size_t req_len,
                    uint8_t *resp, size_t resp_cap, uint32_t timeout_ms);
int ov_diag_keepalive(int handle, uint32_t timeout_ms);
int ov_diag_close(int handle);
int ov_diag_get_ids(int handle, uint32_t *tx_id, uint32_t *rx_id);
void ov_diag_abort_all(void);
void ov_diag_clear_abort(void);
bool ov_diag_aborted(void);
void ov_diag_lock(void);
void ov_diag_unlock(void);

#ifdef __cplusplus
}
#endif

#endif
