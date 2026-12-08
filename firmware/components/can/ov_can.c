#include "ov_can.h"

#include <string.h>

#include "driver/gpio.h"
#include "driver/twai.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#define CAN_TX_GPIO GPIO_NUM_4
#define CAN_RX_GPIO GPIO_NUM_5

static const char *TAG = "can";
static QueueHandle_t s_diag_q;
static QueueHandle_t s_event_q;
static SemaphoreHandle_t s_lock;
static SemaphoreHandle_t s_mode_sem;
static TaskHandle_t s_task;
static volatile ov_can_mode_t s_mode = OV_CAN_MODE_LISTEN_ONLY;
static volatile uint32_t s_bitrate = 500000;
static volatile bool s_installed;
static volatile bool s_reconfigure;
static volatile uint32_t s_bus_off_attempts;
static ov_can_stats_t s_stats;
static ov_can_filter_t s_filters[OV_CAN_MAX_FILTERS];
static size_t s_filter_count;

static bool filter_match(const ov_can_frame_t *f)
{
    if (s_filter_count == 0) {
        return true;
    }
    for (size_t i = 0; i < s_filter_count; i++) {
        if (s_filters[i].ext != f->ext) {
            continue;
        }
        if ((f->id & s_filters[i].mask) == (s_filters[i].id & s_filters[i].mask)) {
            return true;
        }
    }
    return false;
}

static const twai_timing_config_t k_timing_125 = TWAI_TIMING_CONFIG_125KBITS();
static const twai_timing_config_t k_timing_250 = TWAI_TIMING_CONFIG_250KBITS();
static const twai_timing_config_t k_timing_500 = TWAI_TIMING_CONFIG_500KBITS();
static const twai_timing_config_t k_timing_1m = TWAI_TIMING_CONFIG_1MBITS();

static const twai_timing_config_t *timing_for(uint32_t bitrate)
{
    switch (bitrate) {
    case 125000: return &k_timing_125;
    case 250000: return &k_timing_250;
    case 500000: return &k_timing_500;
    case 1000000: return &k_timing_1m;
    default: return NULL;
    }
}

static esp_err_t can_install_locked(void)
{
    twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT(
        CAN_TX_GPIO, CAN_RX_GPIO,
        s_mode == OV_CAN_MODE_ACTIVE ? TWAI_MODE_NORMAL : TWAI_MODE_LISTEN_ONLY);
    g.rx_queue_len = 512;
    g.tx_queue_len = 16;
    g.alerts_enabled = TWAI_ALERT_BUS_OFF | TWAI_ALERT_ERR_PASS | TWAI_ALERT_BUS_ERROR;
    const twai_timing_config_t *t = timing_for(s_bitrate);
    if (!t) {
        return ESP_ERR_INVALID_ARG;
    }
    twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
    esp_err_t err = twai_driver_install(&g, t, &f);
    if (err != ESP_OK) {
        return err;
    }
    err = twai_start();
    if (err != ESP_OK) {
        twai_driver_uninstall();
        return err;
    }
    s_installed = true;
    return ESP_OK;
}

static void can_uninstall_locked(void)
{
    if (!s_installed) {
        return;
    }
    twai_stop();
    twai_driver_uninstall();
    s_installed = false;
}

static void can_task(void *arg)
{
    (void)arg;
    while (1) {
        if (s_reconfigure) {
            s_reconfigure = false;
            xSemaphoreTake(s_lock, portMAX_DELAY);
            can_uninstall_locked();
            esp_err_t err = can_install_locked();
            xSemaphoreGive(s_lock);
            if (err != ESP_OK) {
                ESP_LOGE(TAG, "reinstall failed: %s", esp_err_to_name(err));
                vTaskDelay(pdMS_TO_TICKS(500));
            } else {
                ESP_LOGI(TAG, "installed %s @ %u", s_mode == OV_CAN_MODE_ACTIVE ? "active" : "listen-only",
                         (unsigned)s_bitrate);
            }
            xSemaphoreGive(s_mode_sem);
            s_bus_off_attempts = 0;
            continue;
        }

        if (s_installed) {
            twai_message_t msg;
            esp_err_t err = twai_receive(&msg, pdMS_TO_TICKS(50));
            if (err == ESP_OK) {
                ov_can_frame_t f = {0};
                f.id = msg.identifier;
                f.ext = msg.extd;
                f.rtr = msg.rtr;
                f.dlc = msg.data_length_code > 8 ? 8 : msg.data_length_code;
                memcpy(f.data, msg.data, f.dlc);
                f.timestamp_ms = (uint32_t)(esp_timer_get_time() / 1000);
                s_stats.rx_frames++;
                if (xQueueSend(s_diag_q, &f, 0) != pdTRUE) {
                    s_stats.rx_dropped++;
                }
                if (filter_match(&f)) {
                    ov_can_event_t ev = {.type = OV_CAN_EVENT_FRAME, .frame = f};
                    (void)xQueueSend(s_event_q, &ev, 0);
                }
            } else if (err != ESP_ERR_TIMEOUT) {
                /* Driver may be uninstalled during a mode change. */
            }

            twai_status_info_t st;
            if (twai_get_status_info(&st) == ESP_OK) {
                s_stats.state = (uint8_t)st.state;
                if (st.state == TWAI_STATE_BUS_OFF) {
                    s_stats.bus_off_count++;
                    ov_can_event_t ev = {.type = OV_CAN_EVENT_STATE, .value = st.state};
                    (void)xQueueSend(s_event_q, &ev, 0);
                    if (s_bus_off_attempts < 3 && s_mode == OV_CAN_MODE_ACTIVE) {
                        s_bus_off_attempts++;
                        ESP_LOGW(TAG, "bus-off, recovery attempt %u", (unsigned)s_bus_off_attempts);
                        twai_initiate_recovery();
                        vTaskDelay(pdMS_TO_TICKS(1000));
                        twai_start();
                    } else if (s_mode == OV_CAN_MODE_ACTIVE) {
                        ESP_LOGE(TAG, "bus-off recovery exhausted; forcing listen-only");
                        s_mode = OV_CAN_MODE_LISTEN_ONLY;
                        s_reconfigure = true;
                    }
                } else if (st.state == TWAI_STATE_RUNNING) {
                    s_bus_off_attempts = 0;
                }
            }
        } else {
            vTaskDelay(pdMS_TO_TICKS(50));
        }
    }
}

esp_err_t ov_can_init(void)
{
    s_diag_q = xQueueCreate(512, sizeof(ov_can_frame_t));
    s_event_q = xQueueCreate(256, sizeof(ov_can_event_t));
    s_lock = xSemaphoreCreateMutex();
    s_mode_sem = xSemaphoreCreateBinary();
    if (!s_diag_q || !s_event_q || !s_lock || !s_mode_sem) {
        return ESP_ERR_NO_MEM;
    }
    s_mode = OV_CAN_MODE_LISTEN_ONLY;
    s_reconfigure = true;
    if (xTaskCreate(can_task, "can", 6144, NULL, 12, &s_task) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    for (int i = 0; i < 100 && !s_installed; i++) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    return s_installed ? ESP_OK : ESP_ERR_TIMEOUT;
}

esp_err_t ov_can_set_mode(ov_can_mode_t mode)
{
    if (mode != OV_CAN_MODE_LISTEN_ONLY && mode != OV_CAN_MODE_ACTIVE) {
        return ESP_ERR_INVALID_ARG;
    }
    s_mode = mode;
    while (xSemaphoreTake(s_mode_sem, 0) == pdTRUE) {
    }
    s_reconfigure = true;
    if (xSemaphoreTake(s_mode_sem, pdMS_TO_TICKS(1500)) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }
    return ESP_OK;
}

esp_err_t ov_can_configure(uint32_t bitrate, ov_can_mode_t mode)
{
    if (!timing_for(bitrate)) {
        return ESP_ERR_INVALID_ARG;
    }
    s_bitrate = bitrate;
    return ov_can_set_mode(mode);
}

esp_err_t ov_can_send(uint32_t id, bool ext, const uint8_t *data, uint8_t len)
{
    if (s_mode != OV_CAN_MODE_ACTIVE || !s_installed || len > 8) {
        return ESP_ERR_INVALID_STATE;
    }
    twai_message_t msg = {0};
    msg.identifier = id;
    msg.extd = ext;
    msg.data_length_code = len;
    if (data && len) {
        memcpy(msg.data, data, len);
    }
    esp_err_t err = twai_transmit(&msg, pdMS_TO_TICKS(100));
    if (err == ESP_OK) {
        s_stats.tx_frames++;
    }
    return err;
}

esp_err_t ov_can_set_filters(const ov_can_filter_t *filters, size_t count)
{
    if (count > OV_CAN_MAX_FILTERS || (count && !filters)) {
        return ESP_ERR_INVALID_ARG;
    }
    xSemaphoreTake(s_lock, portMAX_DELAY);
    s_filter_count = count;
    if (count) {
        memcpy(s_filters, filters, count * sizeof(*filters));
    }
    xSemaphoreGive(s_lock);
    return ESP_OK;
}

ov_can_mode_t ov_can_get_mode(void)
{
    return s_mode;
}

bool ov_can_is_active(void)
{
    return s_mode == OV_CAN_MODE_ACTIVE;
}

uint32_t ov_can_get_bitrate(void)
{
    return s_bitrate;
}

QueueHandle_t ov_can_diag_queue(void)
{
    return s_diag_q;
}

QueueHandle_t ov_can_event_queue(void)
{
    return s_event_q;
}

void ov_can_get_stats(ov_can_stats_t *out)
{
    if (out) {
        *out = s_stats;
        out->state = s_stats.state;
    }
}
