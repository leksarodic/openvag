#include "ov_device_info.h"

#include <stdio.h>
#include <string.h>

#include "esp_app_desc.h"
#include "esp_mac.h"
#include "esp_timer.h"

static ov_device_info_t s_info;

esp_err_t ov_device_info_init(void)
{
    memset(&s_info, 0, sizeof(s_info));
    strncpy(s_info.hw_rev, "A", sizeof(s_info.hw_rev) - 1);
    const esp_app_desc_t *app = esp_app_get_description();
    if (app) {
        strncpy(s_info.fw_ver, app->version, sizeof(s_info.fw_ver) - 1);
        strncpy(s_info.build_id, app->idf_ver, sizeof(s_info.build_id) - 1);
    }
    uint8_t mac[6] = {0};
    if (esp_read_mac(mac, ESP_MAC_WIFI_STA) == ESP_OK) {
        snprintf(s_info.serial, sizeof(s_info.serial), "%02X%02X%02X%02X%02X%02X",
                 mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    }
    s_info.caps = OV_CAP_CAN | OV_CAP_TP20 | OV_CAP_KWP | OV_CAP_ISOTP | OV_CAP_UDS |
                  OV_CAP_KLINE | OV_CAP_OTA | OV_CAP_LISTEN_ONLY | OV_CAP_WIFI | OV_CAP_BLE;
    return ESP_OK;
}

const ov_device_info_t *ov_device_info_get(void)
{
    return &s_info;
}

uint32_t ov_device_info_uptime_s(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000000);
}
