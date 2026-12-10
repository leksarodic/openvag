#include "ov_usb.h"

#include <stdlib.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "ov_sha256.h"
#include "ov_can.h"
#include "ov_diag.h"
#include "ov_device_info.h"
#include "ov_frame.h"
#include "ov_kline_fw.h"

static const char *TAG = "usb";
static QueueHandle_t s_cmd_q;
static adc_oneshot_unit_handle_t s_adc;
static bool s_adc_ready;
static TaskHandle_t s_task;
static ov_frame_t s_tx;
static uint8_t s_wire[OV_FRAME_MAX_PAYLOAD + 16];

static uint32_t s_ota_size;
static uint32_t s_ota_offset;
static bool s_ota_active;
static esp_ota_handle_t s_ota_handle;
static const esp_partition_t *s_ota_part;
static ov_sha256_ctx_t s_sha;
static uint8_t s_ota_expected[32];

static uint16_t rd16(const uint8_t *p)
{
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t rd32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static void wr16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
}

static void wr32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

static void send_msg(uint8_t type, uint16_t seq, const uint8_t *body, uint16_t len)
{
    if (len > OV_FRAME_MAX_BODY) {
        return;
    }
    s_tx.version = OV_FRAME_VERSION;
    s_tx.type = type;
    s_tx.flags = 0;
    s_tx.seq = seq;
    s_tx.len = len;
    if (len && body) {
        memcpy(s_tx.body, body, len);
    }
    size_t n = ov_frame_encode(&s_tx, s_wire, sizeof(s_wire));
    if (n == 0) {
        return;
    }
    int written = usb_serial_jtag_write_bytes(s_wire, n, pdMS_TO_TICKS(1000));
    if (written < 0) {
        ESP_LOGW(TAG, "USB write failed");
    }
}

static void send_error(uint16_t seq, uint16_t code, const char *text)
{
    uint8_t body[128];
    size_t tlen = text ? strlen(text) : 0;
    if (tlen > sizeof(body) - 3) {
        tlen = sizeof(body) - 3;
    }
    wr16(&body[0], code);
    body[2] = (uint8_t)tlen;
    if (tlen) {
        memcpy(&body[3], text, tlen);
    }
    send_msg(OV_MSG_ERROR, seq, body, (uint16_t)(3 + tlen));
}

static uint16_t append_string(uint8_t *body, uint16_t pos, const char *s)
{
    size_t n = s ? strlen(s) : 0;
    if (n > 255) {
        n = 255;
    }
    body[pos++] = (uint8_t)n;
    if (n) {
        memcpy(&body[pos], s, n);
        pos += (uint16_t)n;
    }
    return pos;
}

static void status_hw_init(void)
{
    adc_oneshot_unit_init_cfg_t init = {
        .unit_id = ADC_UNIT_1,
    };
    if (adc_oneshot_new_unit(&init, &s_adc) == ESP_OK) {
        adc_oneshot_chan_cfg_t ch = {
            .atten = ADC_ATTEN_DB_12,
            .bitwidth = ADC_BITWIDTH_DEFAULT,
        };
        s_adc_ready = adc_oneshot_config_channel(s_adc, ADC_CHANNEL_0, &ch) == ESP_OK;
    }
    gpio_config_t io = {
        .pin_bit_mask = 1ULL << 7,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&io);
}

static void send_status(uint16_t seq)
{
    ov_can_stats_t stats;
    ov_can_get_stats(&stats);
    uint32_t vbat_mv = 0;
    bool adc_ok = false;
    if (s_adc_ready) {
        int raw = 0;
        if (adc_oneshot_read(s_adc, ADC_CHANNEL_0, &raw) == ESP_OK) {
            /* 12 dB attenuation, 12-bit. Divider is 150k/10k (16:1). Uncalibrated. */
            vbat_mv = (uint32_t)((raw * 3100u / 4095u) * 16u);
            adc_ok = true;
        }
    }
    bool pgood = gpio_get_level(GPIO_NUM_7) != 0;
    bool usb = usb_serial_jtag_is_connected();

    uint8_t body[40];
    uint16_t p = 0;
    wr32(&body[p], ov_device_info_uptime_s());
    p += 4;
    body[p++] = (uint8_t)ov_can_get_mode();
    body[p++] = stats.state;
    wr32(&body[p], ov_can_get_bitrate());
    p += 4;
    wr32(&body[p], stats.rx_frames);
    p += 4;
    wr32(&body[p], stats.tx_frames);
    p += 4;
    wr32(&body[p], stats.rx_dropped);
    p += 4;
    wr32(&body[p], stats.bus_off_count);
    p += 4;
    wr16(&body[p], (uint16_t)(vbat_mv > 0xFFFFu ? 0xFFFFu : vbat_mv));
    p += 2;
    body[p++] = (uint8_t)((pgood ? 1u : 0u) | (usb ? 2u : 0u) | (adc_ok ? 4u : 0u));
    body[p++] = (uint8_t)esp_reset_reason();
    wr32(&body[p], (uint32_t)esp_get_free_heap_size());
    p += 4;
    wr32(&body[p], (uint32_t)esp_get_minimum_free_heap_size());
    p += 4;
    send_msg(OV_MSG_STATUS, seq, body, p);
}

static void send_info(uint8_t type, uint16_t seq)
{
    const ov_device_info_t *info = ov_device_info_get();
    uint8_t body[512];
    uint16_t p = 0;
    body[p++] = OV_FRAME_VERSION;
    wr32(&body[p], info->caps);
    p += 4;
    wr32(&body[p], ov_device_info_uptime_s());
    p += 4;
    p = append_string(body, p, info->hw_rev);
    p = append_string(body, p, info->fw_ver);
    p = append_string(body, p, info->serial);
    p = append_string(body, p, info->build_id);
    send_msg(type, seq, body, p);
}

static void drain_events(void)
{
    ov_can_event_t ev;
    ov_can_frame_t frames[16];
    size_t count = 0;
    uint32_t state = 0;
    bool have_state = false;

    while (xQueueReceive(ov_can_event_queue(), &ev, 0) == pdTRUE) {
        if (ev.type == OV_CAN_EVENT_FRAME && count < 16) {
            frames[count++] = ev.frame;
        } else if (ev.type == OV_CAN_EVENT_STATE) {
            state = ev.value;
            have_state = true;
        }
    }
    if (count) {
        uint8_t body[2 + 16 * 18];
        body[0] = 1;
        body[1] = (uint8_t)count;
        uint16_t p = 2;
        for (size_t i = 0; i < count; i++) {
            wr32(&body[p], frames[i].timestamp_ms);
            p += 4;
            wr32(&body[p], frames[i].id);
            p += 4;
            body[p++] = (uint8_t)((frames[i].ext ? 1u : 0u) | (frames[i].rtr ? 2u : 0u));
            body[p++] = frames[i].dlc;
            memcpy(&body[p], frames[i].data, 8);
            p += 8;
        }
        send_msg(OV_MSG_EVENT, 0, body, p);
    }
    if (have_state) {
        uint8_t body[5] = {2};
        wr32(&body[1], state);
        send_msg(OV_MSG_EVENT, 0, body, sizeof(body));
    }
}

static void handle_ota_begin(uint16_t seq, const uint8_t *body, uint16_t len)
{
    if (len < 36) {
        send_error(seq, 0x0004, "OTA_BEGIN needs size and SHA-256");
        return;
    }
    if (s_ota_active) {
        esp_ota_abort(s_ota_handle);
        s_ota_active = false;
    }
    s_ota_size = rd32(body);
    memcpy(s_ota_expected, &body[4], 32);
    s_ota_part = esp_ota_get_next_update_partition(NULL);
    if (!s_ota_part) {
        send_error(seq, 0x000D, "no OTA partition");
        return;
    }
    if (s_ota_size == 0 || s_ota_size > s_ota_part->size) {
        send_error(seq, 0x000D, "image too large");
        return;
    }
    esp_err_t err = esp_ota_begin(s_ota_part, s_ota_size, &s_ota_handle);
    if (err != ESP_OK) {
        send_error(seq, 0x000D, "esp_ota_begin failed");
        return;
    }
    ov_sha256_init(&s_sha);
    s_ota_offset = 0;
    s_ota_active = true;
    uint8_t resp[6];
    wr16(&resp[0], 4096);
    wr32(&resp[2], s_ota_part->size);
    send_msg(OV_MSG_OTA_BEGIN_ACK, seq, resp, sizeof(resp));
}

static void handle_ota_data(uint16_t seq, const uint8_t *body, uint16_t len)
{
    if (!s_ota_active) {
        send_error(seq, 0x000E, "OTA not started");
        return;
    }
    if (len < 5) {
        send_error(seq, 0x0004, "OTA_DATA too short");
        return;
    }
    uint32_t offset = rd32(body);
    uint16_t data_len = (uint16_t)(len - 4);
    if (offset != s_ota_offset || offset + data_len > s_ota_size) {
        send_error(seq, 0x0004, "OTA offset mismatch");
        return;
    }
    esp_err_t err = esp_ota_write(s_ota_handle, &body[4], data_len);
    if (err != ESP_OK) {
        send_error(seq, 0x000E, "esp_ota_write failed");
        return;
    }
    ov_sha256_update(&s_sha, &body[4], data_len);
    s_ota_offset += data_len;
    uint8_t resp[4];
    wr32(resp, s_ota_offset);
    send_msg(OV_MSG_OTA_DATA_ACK, seq, resp, sizeof(resp));
}

static void handle_ota_end(uint16_t seq)
{
    if (!s_ota_active) {
        send_error(seq, 0x000E, "OTA not started");
        return;
    }
    uint8_t digest[32];
    ov_sha256_final(&s_sha, digest);
    if (s_ota_offset != s_ota_size || memcmp(digest, s_ota_expected, 32) != 0) {
        esp_ota_abort(s_ota_handle);
        s_ota_active = false;
        send_error(seq, 0x000E, "OTA size or SHA-256 mismatch");
        return;
    }
    esp_err_t err = esp_ota_end(s_ota_handle);
    if (err != ESP_OK) {
        s_ota_active = false;
        send_error(seq, 0x000E, "esp_ota_end failed");
        return;
    }
    err = esp_ota_set_boot_partition(s_ota_part);
    if (err != ESP_OK) {
        s_ota_active = false;
        send_error(seq, 0x000E, "set boot partition failed");
        return;
    }
    s_ota_active = false;
    uint8_t ok = 0;
    send_msg(OV_MSG_OTA_END_ACK, seq, &ok, 1);
    usb_serial_jtag_wait_tx_done(pdMS_TO_TICKS(1000));
    vTaskDelay(pdMS_TO_TICKS(500));
    esp_restart();
}

static void handle_frame(ov_frame_t *f)
{
    const uint8_t *b = f->body;
    uint16_t n = f->len;
    switch (f->type) {
    case OV_MSG_HELLO:
        if (n < 2) {
            send_error(f->seq, 0x0004, "HELLO too short");
            break;
        }
        if (b[0] > OV_FRAME_VERSION || b[1] < OV_FRAME_VERSION) {
            send_error(f->seq, 0x0002, "unsupported protocol version");
            break;
        }
        send_info(OV_MSG_HELLO_ACK, f->seq);
        break;
    case OV_MSG_GET_INFO:
        send_info(OV_MSG_INFO, f->seq);
        break;
    case OV_MSG_GET_STATUS:
        send_status(f->seq);
        break;
    case OV_MSG_SET_MODE: {
        if (n < 1) {
            send_error(f->seq, 0x0004, "SET_MODE too short");
            break;
        }
        ov_can_mode_t mode = b[0] ? OV_CAN_MODE_ACTIVE : OV_CAN_MODE_LISTEN_ONLY;
        if (mode == OV_CAN_MODE_LISTEN_ONLY) {
            ov_diag_abort_all();
        } else {
            ov_diag_clear_abort();
        }
        esp_err_t err = ov_can_set_mode(mode);
        uint8_t resp[2] = {(uint8_t)mode, 0};
        if (err != ESP_OK) {
            send_error(f->seq, 0x0006, "CAN mode change failed");
            break;
        }
        send_msg(OV_MSG_MODE, f->seq, resp, sizeof(resp));
        break;
    }
    case OV_MSG_CAN_CONFIG: {
        if (n < 5) {
            send_error(f->seq, 0x0004, "CAN_CONFIG too short");
            break;
        }
        uint32_t bitrate = rd32(b);
        ov_can_mode_t mode = b[4] ? OV_CAN_MODE_ACTIVE : OV_CAN_MODE_LISTEN_ONLY;
        esp_err_t err = ov_can_configure(bitrate, mode);
        if (err != ESP_OK) {
            send_error(f->seq, 0x0004, "unsupported bitrate");
            break;
        }
        uint8_t resp[5];
        wr32(resp, bitrate);
        resp[4] = (uint8_t)mode;
        send_msg(OV_MSG_CAN_CONFIG_ACK, f->seq, resp, sizeof(resp));
        break;
    }
    case OV_MSG_CAN_SEND: {
        if (n < 6) {
            send_error(f->seq, 0x0004, "CAN_SEND too short");
            break;
        }
        uint32_t id = rd32(b);
        uint8_t flags = b[4];
        uint8_t dlc = b[5];
        if (dlc > 8 || n < 6 + dlc) {
            send_error(f->seq, 0x0004, "invalid CAN length");
            break;
        }
        if (flags & 2u) {
            send_error(f->seq, 0x0004, "RTR transmit not supported");
            break;
        }
        esp_err_t err = ov_can_send(id, (flags & 1u) != 0, &b[6], dlc);
        if (err != ESP_OK) {
            send_error(f->seq, 0x0006, "CAN transmit failed");
            break;
        }
        uint8_t ok = 0;
        send_msg(OV_MSG_CAN_TX_RESULT, f->seq, &ok, 1);
        break;
    }
    case OV_MSG_CAN_FILTER: {
        if (n < 1 || b[0] > OV_CAN_MAX_FILTERS) {
            send_error(f->seq, 0x0004, "invalid filter count");
            break;
        }
        uint8_t count = b[0];
        if (n < 1 + count * 9u) {
            send_error(f->seq, 0x0004, "filter body short");
            break;
        }
        ov_can_filter_t filters[OV_CAN_MAX_FILTERS];
        for (uint8_t i = 0; i < count; i++) {
            const uint8_t *p = &b[1 + i * 9u];
            filters[i].id = rd32(p);
            filters[i].mask = rd32(p + 4);
            filters[i].ext = p[8] != 0;
        }
        esp_err_t err = ov_can_set_filters(filters, count);
        if (err != ESP_OK) {
            send_error(f->seq, 0x0004, "filter setup failed");
            break;
        }
        uint8_t resp = count;
        send_msg(OV_MSG_CAN_FILTER_ACK, f->seq, &resp, 1);
        break;
    }
    case OV_MSG_DIAG_OPEN: {
        if (n < 3) {
            send_error(f->seq, 0x0004, "DIAG_OPEN too short");
            break;
        }
        uint8_t addr = b[0];
        uint8_t proto = b[1];
        uint32_t tx = 0;
        uint32_t rx = 0;
        if (n >= 12) {
            tx = rd32(&b[4]);
            rx = rd32(&b[8]);
        }
        int h = ov_diag_open(addr, proto, tx, rx, 300);
        if (h < 0) {
            send_error(f->seq, 0x000C, "diagnostic channel open failed");
            break;
        }
        uint32_t out_tx = 0;
        uint32_t out_rx = 0;
        ov_diag_get_ids(h, &out_tx, &out_rx);
        uint8_t resp[12];
        resp[0] = (uint8_t)h;
        resp[1] = addr;
        resp[2] = proto;
        resp[3] = 0;
        wr32(&resp[4], out_tx);
        wr32(&resp[8], out_rx);
        send_msg(OV_MSG_DIAG_OPEN_ACK, f->seq, resp, sizeof(resp));
        break;
    }
    case OV_MSG_DIAG_REQUEST: {
        if (n < 3) {
            send_error(f->seq, 0x0004, "DIAG_REQUEST too short");
            break;
        }
        uint8_t h = b[0];
        uint16_t timeout = rd16(&b[1]);
        static uint8_t resp[OV_FRAME_MAX_BODY];
        int r = ov_diag_request(h, &b[3], n - 3u, &resp[2], sizeof(resp) - 2u, timeout);
        if (r < 0) {
            resp[0] = h;
            resp[1] = 2;
            send_msg(OV_MSG_DIAG_RESPONSE, f->seq, resp, 2);
            break;
        }
        resp[0] = h;
        resp[1] = 0;
        send_msg(OV_MSG_DIAG_RESPONSE, f->seq, resp, (uint16_t)(2 + r));
        break;
    }
    case OV_MSG_DIAG_CLOSE: {
        if (n < 1) {
            send_error(f->seq, 0x0004, "DIAG_CLOSE too short");
            break;
        }
        int r = ov_diag_close(b[0]);
        uint8_t resp[2] = {b[0], (uint8_t)(r == 0 ? 0 : 1)};
        send_msg(OV_MSG_DIAG_CLOSE_ACK, f->seq, resp, sizeof(resp));
        break;
    }
    case OV_MSG_KLINE_INIT: {
        if (n < 4) {
            send_error(f->seq, 0x0004, "KLINE_INIT too short");
            break;
        }
        uint8_t addr = b[0];
        uint16_t timeout = rd16(&b[2]);
        uint8_t kb1 = 0;
        uint8_t kb2 = 0;
        ov_kline_proto_t proto = OV_KLINE_PROTO_UNKNOWN;
        (void)ov_kline_init();
        int r = ov_kline_init_session(addr, timeout, &kb1, &kb2, &proto);
        uint8_t resp[4] = {(uint8_t)(r == 0 ? 0 : 0xFF), kb1, kb2, (uint8_t)proto};
        send_msg(OV_MSG_KLINE_INIT_ACK, f->seq, resp, sizeof(resp));
        break;
    }
    case OV_MSG_OTA_BEGIN:
        handle_ota_begin(f->seq, b, n);
        break;
    case OV_MSG_OTA_DATA:
        handle_ota_data(f->seq, b, n);
        break;
    case OV_MSG_OTA_END:
        handle_ota_end(f->seq);
        break;
    case OV_MSG_EMERGENCY_STOP:
        ov_diag_abort_all();
        (void)ov_can_set_mode(OV_CAN_MODE_LISTEN_ONLY);
        {
            uint8_t resp = 0;
            send_msg(OV_MSG_EMERGENCY_STOP_ACK, f->seq, &resp, 1);
        }
        break;
    default:
        send_error(f->seq, 0x0003, "unknown command");
        break;
    }
}

static void usb_task(void *arg)
{
    (void)arg;
    uint8_t cobs[OV_FRAME_MAX_PAYLOAD + 2];
    size_t cobs_len = 0;
    uint8_t buf[512];

    for (;;) {
        int n = usb_serial_jtag_read_bytes(buf, sizeof(buf), pdMS_TO_TICKS(20));
        if (n > 0) {
            for (int i = 0; i < n; i++) {
                if (buf[i] == 0x00) {
                    if (cobs_len) {
                        ov_frame_t *f = malloc(sizeof(ov_frame_t));
                        if (f && ov_frame_decode(cobs, cobs_len, f) == 0) {
                            if (f->type == OV_MSG_EMERGENCY_STOP) {
                                ov_diag_abort_all();
                            }
                            if (xQueueSend(s_cmd_q, &f, 0) != pdTRUE) {
                                free(f);
                            }
                        } else if (f) {
                            free(f);
                        }
                    }
                    cobs_len = 0;
                } else if (cobs_len < sizeof(cobs)) {
                    cobs[cobs_len++] = buf[i];
                } else {
                    cobs_len = 0;
                }
            }
        }

        ov_frame_t *f = NULL;
        if (xQueueReceive(s_cmd_q, &f, 0) == pdTRUE) {
            handle_frame(f);
            free(f);
        }
        drain_events();
    }
}

esp_err_t ov_usb_init(void)
{
    usb_serial_jtag_driver_config_t cfg = {
        .tx_buffer_size = 4096,
        .rx_buffer_size = 4096,
    };
    status_hw_init();
    esp_err_t err = usb_serial_jtag_driver_install(&cfg);
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }
    s_cmd_q = xQueueCreate(4, sizeof(ov_frame_t *));
    if (!s_cmd_q) {
        return ESP_ERR_NO_MEM;
    }
    if (xTaskCreate(usb_task, "usb", 16384, NULL, 10, &s_task) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    ESP_LOGI(TAG, "USB Serial/JTAG protocol task started");
    return ESP_OK;
}

bool ov_usb_connected(void)
{
    return usb_serial_jtag_is_connected();
}
