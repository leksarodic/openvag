#include "ov_web.h"

#include <stdio.h>
#include <string.h>

#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_netif_types.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "ov_api.h"
#include "ov_ble.h"

static const char *TAG = "web";
static char s_ssid[32];
static char s_password[32];
static httpd_handle_t s_server;

extern const char index_html_start[] asm("_binary_index_html_start");
extern const char index_html_end[] asm("_binary_index_html_end");

static esp_err_t root_get(httpd_req_t *req)
{
    size_t len = index_html_end - index_html_start;
    httpd_resp_set_type(req, "text/html");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, index_html_start, len);
}

static esp_err_t wifi_start(void)
{
    uint8_t mac[6] = {0};
    esp_read_mac(mac, ESP_MAC_WIFI_SOFTAP);
    snprintf(s_ssid, sizeof(s_ssid), "OpenVAG-%02X%02X", mac[4], mac[5]);
    snprintf(s_password, sizeof(s_password), "openvag-%02x%02x", mac[4], mac[5]);

    esp_err_t err = esp_netif_init();
    if (err != ESP_OK) {
        return err;
    }
    err = esp_event_loop_create_default();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }
    if (esp_netif_create_default_wifi_ap() == NULL) {
        return ESP_FAIL;
    }

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    err = esp_wifi_init(&cfg);
    if (err != ESP_OK) {
        return err;
    }

    wifi_config_t ap = {0};
    strncpy((char *)ap.ap.ssid, s_ssid, sizeof(ap.ap.ssid));
    strncpy((char *)ap.ap.password, s_password, sizeof(ap.ap.password));
    ap.ap.ssid_len = strlen(s_ssid);
    ap.ap.channel = 6;
    ap.ap.max_connection = 4;
    ap.ap.authmode = WIFI_AUTH_WPA2_PSK;
    ap.ap.pmf_cfg.required = false;

    err = esp_wifi_set_mode(WIFI_MODE_AP);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_wifi_set_config(WIFI_IF_AP, &ap);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_wifi_start();
    if (err != ESP_OK) {
        return err;
    }
    esp_wifi_set_ps(WIFI_PS_NONE);
    /* 34 * 0.25 dBm = 8.5 dBm. The Rev A 300 mA LDO is not rated for 20 dBm peaks. */
    err = esp_wifi_set_max_tx_power(34);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "TX power cap failed (%s); Wi-Fi is not safe on Rev A", esp_err_to_name(err));
    }
    ESP_LOGI(TAG, "AP %s password %s, http://192.168.4.1", s_ssid, s_password);
    return ESP_OK;
}

esp_err_t ov_web_init(void)
{
    esp_err_t err = wifi_start();
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Wi-Fi AP unavailable: %s (USB is unaffected)", esp_err_to_name(err));
        return err;
    }

    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.stack_size = 12288;
    config.max_uri_handlers = 16;
    config.lru_purge_enable = true;
    if (httpd_start(&s_server, &config) != ESP_OK) {
        ESP_LOGE(TAG, "HTTP server failed to start");
        return ESP_FAIL;
    }
    httpd_uri_t root = {
        .uri = "/",
        .method = HTTP_GET,
        .handler = root_get,
        .user_ctx = NULL,
    };
    httpd_register_uri_handler(s_server, &root);
    ov_api_register(s_server);
    if (ov_ble_init() != ESP_OK) {
        ESP_LOGW(TAG, "BLE unavailable; Wi-Fi page still works");
    }
    ESP_LOGI(TAG, "HTTP server on :80");
    return ESP_OK;
}

const char *ov_web_ssid(void)
{
    return s_ssid;
}

const char *ov_web_password(void)
{
    return s_password;
}
