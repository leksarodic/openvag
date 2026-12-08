#ifndef OPENVAG_KLINE_FW_H
#define OPENVAG_KLINE_FW_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define OV_KLINE_UART UART_NUM_1
#define OV_KLINE_TX_GPIO 17
#define OV_KLINE_RX_GPIO 18

typedef enum {
    OV_KLINE_PROTO_UNKNOWN = 0,
    OV_KLINE_PROTO_ISO9141 = 1,
    OV_KLINE_PROTO_KWP2000 = 2,
} ov_kline_proto_t;

esp_err_t ov_kline_init(void);
int ov_kline_init_session(uint8_t address, uint32_t timeout_ms,
                          uint8_t *kb1, uint8_t *kb2, ov_kline_proto_t *proto);
int ov_kline_request(uint8_t target, uint8_t source, const uint8_t *req, size_t req_len,
                     uint8_t *resp, size_t resp_cap, uint32_t timeout_ms);
void ov_kline_deinit(void);

#ifdef __cplusplus
}
#endif

#endif
