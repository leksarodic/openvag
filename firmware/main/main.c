#include <stdbool.h>
#include <stdint.h>

#include "driver/gpio.h"
#include "esp_app_desc.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "ov_can.h"
#include "ov_device_info.h"
#include "ov_diag.h"
#include "ov_storage.h"
#include "ov_usb.h"
#include "ov_web.h"

#define LED_STAT_GPIO GPIO_NUM_38
#define LED_CAN_GPIO GPIO_NUM_39

static const char *TAG = "openvag";

static void led_task(void *arg)
{
    (void)arg;
    gpio_config_t io = {
        .pin_bit_mask = (1ULL << LED_STAT_GPIO) | (1ULL << LED_CAN_GPIO),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&io);
    gpio_set_level(LED_STAT_GPIO, 1);
    gpio_set_level(LED_CAN_GPIO, 1);

    uint32_t last_rx = 0;
    uint32_t tick = 0;
    bool can_pulse = false;
    while (1) {
        ov_can_stats_t st;
        ov_can_get_stats(&st);
        bool connected = ov_usb_connected();
        if (connected) {
            gpio_set_level(LED_STAT_GPIO, 0);
        } else {
            gpio_set_level(LED_STAT_GPIO, (tick % 20) < 1 ? 0 : 1);
        }
        if (st.rx_frames != last_rx) {
            last_rx = st.rx_frames;
            can_pulse = true;
            tick = 0;
        }
        if (can_pulse) {
            gpio_set_level(LED_CAN_GPIO, 0);
            if ((tick % 2) == 1) {
                can_pulse = false;
                gpio_set_level(LED_CAN_GPIO, 1);
            }
        }
        tick++;
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

void app_main(void)
{
    ESP_LOGI(TAG, "OpenVAG diagnostic adapter, firmware %s", esp_app_get_description()->version);

    ESP_ERROR_CHECK(ov_storage_init());
    ESP_ERROR_CHECK(ov_device_info_init());
    ESP_ERROR_CHECK(ov_can_init());
    ESP_ERROR_CHECK(ov_diag_init());
    ESP_ERROR_CHECK(ov_usb_init());
    if (ov_web_init() == ESP_OK) {
        ESP_LOGI(TAG, "Wi-Fi AP: %s password %s http://192.168.4.1",
                 ov_web_ssid(), ov_web_password());
    } else {
        /* Radio failure must not take away USB diagnostics. */
        ESP_LOGW(TAG, "wireless disabled; USB remains available");
    }

    if (xTaskCreate(led_task, "led", 3072, NULL, 4, NULL) != pdPASS) {
        ESP_LOGE(TAG, "LED task creation failed");
    }

    /* A freshly updated image must prove it can boot; otherwise the bootloader rolls back. */
    esp_ota_mark_app_valid_cancel_rollback();

    const ov_device_info_t *info = ov_device_info_get();
    ESP_LOGI(TAG, "hw=%s serial=%s caps=0x%08X", info->hw_rev, info->serial,
             (unsigned)info->caps);
    ESP_LOGI(TAG, "CAN starts in listen-only mode; explicit SET_MODE required for diagnostics");
}
