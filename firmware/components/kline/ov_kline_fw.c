#include "ov_kline_fw.h"

#include <string.h>

#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "ov_kline.h"

static const char *TAG = "kline";
static bool s_ready;

esp_err_t ov_kline_init(void)
{
    const uart_config_t cfg = {
        .baud_rate = 10400,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    esp_err_t err = uart_driver_install(OV_KLINE_UART, 1024, 1024, 0, NULL, 0);
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }
    err = uart_param_config(OV_KLINE_UART, &cfg);
    if (err != ESP_OK) {
        return err;
    }
    err = uart_set_pin(OV_KLINE_UART, OV_KLINE_TX_GPIO, OV_KLINE_RX_GPIO,
                       UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
    if (err != ESP_OK) {
        return err;
    }
    uart_set_line_inverse(OV_KLINE_UART, 0);
    s_ready = true;
    return ESP_OK;
}

int ov_kline_init_session(uint8_t address, uint32_t timeout_ms,
                          uint8_t *kb1, uint8_t *kb2, ov_kline_proto_t *proto)
{
    if (!s_ready) {
        return -1;
    }
    uart_flush(OV_KLINE_UART);
    uart_set_baudrate(OV_KLINE_UART, 5);
    vTaskDelay(pdMS_TO_TICKS(50));
    const uint8_t init[3] = {address, (uint8_t)~address, 0x55};
    uart_write_bytes(OV_KLINE_UART, init, sizeof(init));
    uart_wait_tx_done(OV_KLINE_UART, pdMS_TO_TICKS(200));
    vTaskDelay(pdMS_TO_TICKS(300));
    uart_set_baudrate(OV_KLINE_UART, 10400);
    uart_flush_input(OV_KLINE_UART);

    uint8_t resp[3] = {0};
    int n = uart_read_bytes(OV_KLINE_UART, resp, 3, pdMS_TO_TICKS(timeout_ms));
    if (n < 3 || resp[0] != 0x55) {
        ESP_LOGW(TAG, "5-baud init failed, n=%d sync=0x%02X", n, resp[0]);
        return -2;
    }
    if (kb1) {
        *kb1 = resp[1];
    }
    if (kb2) {
        *kb2 = resp[2];
    }
    if (proto) {
        if (resp[1] == 0x8F && resp[2] == 0xE9) {
            *proto = OV_KLINE_PROTO_KWP2000;
        } else if (resp[1] == 0x08 && resp[2] == 0x94) {
            *proto = OV_KLINE_PROTO_ISO9141;
        } else {
            *proto = OV_KLINE_PROTO_UNKNOWN;
        }
    }
    return 0;
}

int ov_kline_request(uint8_t target, uint8_t source, const uint8_t *req, size_t req_len,
                     uint8_t *resp, size_t resp_cap, uint32_t timeout_ms)
{
    if (!s_ready || !req || !resp) {
        return -1;
    }
    uint8_t frame[OV_KLINE_MAX_DATA + 4];
    size_t n = ov_kline_build_kwp(frame, sizeof(frame), target, source, req, req_len);
    if (n == 0) {
        return -2;
    }
    uart_flush_input(OV_KLINE_UART);
    uart_write_bytes(OV_KLINE_UART, frame, n);
    uart_wait_tx_done(OV_KLINE_UART, pdMS_TO_TICKS(100));

    int got = uart_read_bytes(OV_KLINE_UART, resp, resp_cap, pdMS_TO_TICKS(timeout_ms));
    if (got < 4) {
        return -3;
    }
    size_t expected = (size_t)(resp[0] & 0x3Fu) + 4u;
    if (got < (int)expected || !ov_kline_verify_kwp(resp, expected)) {
        return -4;
    }
    return (int)expected;
}

void ov_kline_deinit(void)
{
    if (s_ready) {
        uart_driver_delete(OV_KLINE_UART);
        s_ready = false;
    }
}
