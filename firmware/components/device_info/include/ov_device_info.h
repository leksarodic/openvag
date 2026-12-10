#ifndef OPENVAG_DEVICE_INFO_H
#define OPENVAG_DEVICE_INFO_H

#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define OV_CAP_CAN (1u << 0)
#define OV_CAP_TP20 (1u << 1)
#define OV_CAP_KWP (1u << 2)
#define OV_CAP_ISOTP (1u << 3)
#define OV_CAP_UDS (1u << 4)
#define OV_CAP_KLINE (1u << 5)
#define OV_CAP_OTA (1u << 6)
#define OV_CAP_CAN_FD (1u << 7) /* never set: ESP32-S3 TWAI is classical CAN only */
#define OV_CAP_LISTEN_ONLY (1u << 8)
#define OV_CAP_WIFI (1u << 9)  /* SoftAP + HTTP/JSON mobile UI */
#define OV_CAP_BLE (1u << 10)  /* GATT status/emergency control, not diagnostics */

typedef struct {
    char hw_rev[16];
    char fw_ver[32];
    char build_id[32];
    char serial[24];
    uint32_t caps;
} ov_device_info_t;

esp_err_t ov_device_info_init(void);
const ov_device_info_t *ov_device_info_get(void);
uint32_t ov_device_info_uptime_s(void);

#ifdef __cplusplus
}
#endif

#endif
