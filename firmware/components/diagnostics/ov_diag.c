#include "ov_diag.h"

#include <string.h>

#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "ov_can.h"

static const char *TAG = "diag";
static volatile bool s_abort;
/* Latched by abort_all and cleared only by an explicit re-enable. A new request
   clears s_abort for the transport, but must not resurrect a cancelled scan. */
static volatile bool s_abort_latched;
static SemaphoreHandle_t s_lock;
static SemaphoreHandle_t s_bus_lock;

typedef struct {
    bool used;
    uint8_t address;
    uint8_t proto;
    uint32_t tx_id;
    uint32_t rx_id;
    ov_tp20_t tp;
    ov_isotp_t iso;
} diag_session_t;

static diag_session_t s_sessions[OV_DIAG_MAX_SESSIONS];

static int diag_send(void *user, uint32_t id, const uint8_t *data, uint8_t len)
{
    (void)user;
    return ov_can_send(id, false, data, len) == ESP_OK ? 0 : -1;
}

static void diag_delay(void *user, uint32_t ms)
{
    (void)user;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static int diag_recv(void *user, uint32_t wanted, uint8_t *data, uint8_t *len,
                     uint32_t timeout_ms)
{
    (void)user;
    int64_t deadline = esp_timer_get_time() + (int64_t)timeout_ms * 1000;
    for (;;) {
        if (s_abort) {
            return -1;
        }
        int64_t now = esp_timer_get_time();
        if (now >= deadline) {
            return 0;
        }
        uint32_t wait_ms = (uint32_t)((deadline - now) / 1000) + 1;
        ov_can_frame_t f;
        if (xQueueReceive(ov_can_diag_queue(), &f, pdMS_TO_TICKS(wait_ms)) != pdTRUE) {
            return 0;
        }
        if (f.id != wanted || f.ext) {
            continue;
        }
        *len = f.dlc > 8 ? 8 : f.dlc;
        memcpy(data, f.data, *len);
        return 1;
    }
}

esp_err_t ov_diag_init(void)
{
    s_lock = xSemaphoreCreateMutex();
    s_bus_lock = xSemaphoreCreateMutex();
    if (!s_lock || !s_bus_lock) {
        return ESP_ERR_NO_MEM;
    }
    memset(s_sessions, 0, sizeof(s_sessions));
    return ESP_OK;
}

int ov_diag_open(uint8_t address, uint8_t proto, uint32_t tx_id, uint32_t rx_id,
                 uint32_t timeout_ms)
{
    if (proto != OV_DIAG_PROTO_TP20_KWP && proto != OV_DIAG_PROTO_ISOTP_UDS) {
        return -1;
    }
    if (!ov_can_is_active()) {
        return -2;
    }
    xSemaphoreTake(s_lock, portMAX_DELAY);
    int handle = -1;
    for (int i = 0; i < OV_DIAG_MAX_SESSIONS; i++) {
        if (!s_sessions[i].used) {
            handle = i;
            break;
        }
    }
    if (handle < 0) {
        xSemaphoreGive(s_lock);
        return -3;
    }
    diag_session_t *s = &s_sessions[handle];
    memset(s, 0, sizeof(*s));
    s->address = address;
    s->proto = proto;
    s->tx_id = tx_id;
    s->rx_id = rx_id;
    s_abort = false;

    if (proto == OV_DIAG_PROTO_TP20_KWP) {
        ov_tp20_init(&s->tp, diag_send, diag_recv, diag_delay, s);
        int r = ov_tp20_open(&s->tp, address, timeout_ms ? timeout_ms : 300);
        if (r < 0) {
            ESP_LOGW(TAG, "TP2.0 open 0x%02X failed: %d", address, r);
            xSemaphoreGive(s_lock);
            return -10 + r;
        }
        s->tx_id = s->tp.tx_id;
        s->rx_id = s->tp.rx_id;
        tx_id = s->tx_id;
        rx_id = s->rx_id;
    } else {
        ov_isotp_init(&s->iso, diag_send, diag_recv, diag_delay, s);
        ov_isotp_config(&s->iso, tx_id, rx_id, false, 0x00, 0, 0);
    }
    s->used = true;
    xSemaphoreGive(s_lock);
    ESP_LOGI(TAG, "session %d open addr=0x%02X proto=%u tx=0x%03X rx=0x%03X",
             handle, address, proto, (unsigned)tx_id, (unsigned)rx_id);
    return handle;
}

int ov_diag_request(int handle, const uint8_t *req, size_t req_len,
                    uint8_t *resp, size_t resp_cap, uint32_t timeout_ms)
{
    if (handle < 0 || handle >= OV_DIAG_MAX_SESSIONS || !s_sessions[handle].used) {
        return -1;
    }
    diag_session_t *s = &s_sessions[handle];
    s_abort = false;
    if (s->proto == OV_DIAG_PROTO_TP20_KWP) {
        return ov_tp20_request(&s->tp, req, req_len, resp, resp_cap, timeout_ms);
    }
    int n = ov_isotp_send(&s->iso, req, req_len, timeout_ms);
    if (n < 0) {
        return n;
    }
    return ov_isotp_recv(&s->iso, resp, resp_cap, timeout_ms);
}

int ov_diag_keepalive(int handle, uint32_t timeout_ms)
{
    if (handle < 0 || handle >= OV_DIAG_MAX_SESSIONS || !s_sessions[handle].used) {
        return -1;
    }
    if (s_sessions[handle].proto != OV_DIAG_PROTO_TP20_KWP) {
        return 0;
    }
    return ov_tp20_keepalive(&s_sessions[handle].tp, timeout_ms);
}

int ov_diag_close(int handle)
{
    if (handle < 0 || handle >= OV_DIAG_MAX_SESSIONS) {
        return -1;
    }
    xSemaphoreTake(s_lock, portMAX_DELAY);
    diag_session_t *s = &s_sessions[handle];
    if (!s->used) {
        xSemaphoreGive(s_lock);
        return -2;
    }
    if (s->proto == OV_DIAG_PROTO_TP20_KWP) {
        ov_tp20_close(&s->tp, 50);
    }
    s->used = false;
    xSemaphoreGive(s_lock);
    return 0;
}

int ov_diag_get_ids(int handle, uint32_t *tx_id, uint32_t *rx_id)
{
    if (handle < 0 || handle >= OV_DIAG_MAX_SESSIONS || !s_sessions[handle].used) {
        return -1;
    }
    if (tx_id) {
        *tx_id = s_sessions[handle].tx_id;
    }
    if (rx_id) {
        *rx_id = s_sessions[handle].rx_id;
    }
    return 0;
}

void ov_diag_abort_all(void)
{
    s_abort = true;
    s_abort_latched = true;
    for (int i = 0; i < OV_DIAG_MAX_SESSIONS; i++) {
        if (s_sessions[i].used) {
            if (s_sessions[i].proto == OV_DIAG_PROTO_TP20_KWP) {
                ov_tp20_abort(&s_sessions[i].tp);
            }
            s_sessions[i].used = false;
        }
    }
}

void ov_diag_clear_abort(void)
{
    s_abort = false;
    s_abort_latched = false;
}

bool ov_diag_aborted(void)
{
    return s_abort_latched;
}

void ov_diag_lock(void)
{
    xSemaphoreTake(s_bus_lock, portMAX_DELAY);
}

void ov_diag_unlock(void)
{
    xSemaphoreGive(s_bus_lock);
}
