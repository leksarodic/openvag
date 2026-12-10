#include "ov_api.h"

#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "ov_can.h"
#include "ov_device_info.h"
#include "ov_device_status.h"
#include "ov_diag.h"
#include "ov_kwp.h"
#include "ov_web.h"

static const char *TAG = "api";

typedef struct {
    char *buf;
    size_t cap;
    size_t len;
    bool ok;
} jb_t;

typedef struct {
    uint8_t addr;
    const char *name;
} module_t;

static const module_t k_modules[] = {
    {0x01, "Engine"},
    {0x03, "ABS / ESP"},
    {0x08, "Heating / Air Conditioning"},
    {0x09, "Central Electronics"},
    {0x15, "Airbag"},
    {0x17, "Instruments"},
    {0x19, "CAN Gateway"},
    {0x25, "Immobilizer"},
    {0x42, "Driver Door"},
    {0x44, "Steering Assist"},
    {0x46, "Central Convenience"},
    {0x52, "Passenger Door"},
    {0x56, "Radio"},
};

static int s_live_handle = -1;
static uint8_t s_live_module;
static uint8_t s_live_group;

static void jb_init(jb_t *j, size_t cap)
{
    j->buf = malloc(cap);
    j->cap = cap;
    j->len = 0;
    j->ok = j->buf != NULL;
    if (j->buf) {
        j->buf[0] = 0;
    }
}

static void jb_free(jb_t *j)
{
    free(j->buf);
    j->buf = NULL;
}

static void jb_raw(jb_t *j, const char *s)
{
    if (!j->ok || !s) {
        return;
    }
    size_t n = strlen(s);
    if (j->len + n + 1 >= j->cap) {
        j->ok = false;
        return;
    }
    memcpy(&j->buf[j->len], s, n);
    j->len += n;
    j->buf[j->len] = 0;
}

static void jb_printf(jb_t *j, const char *fmt, ...)
{
    if (!j->ok) {
        return;
    }
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(&j->buf[j->len], j->cap - j->len, fmt, ap);
    va_end(ap);
    if (n < 0 || (size_t)n >= j->cap - j->len) {
        j->ok = false;
        return;
    }
    j->len += (size_t)n;
}

static void jb_str(jb_t *j, const char *s)
{
    if (!j->ok) {
        return;
    }
    jb_raw(j, "\"");
    if (s) {
        for (const unsigned char *p = (const unsigned char *)s; *p; p++) {
            char esc[8];
            if (*p == '"' || *p == '\\') {
                snprintf(esc, sizeof(esc), "\\%c", *p);
                jb_raw(j, esc);
            } else if (*p == '\n') {
                jb_raw(j, "\\n");
            } else if (*p == '\r') {
                jb_raw(j, "\\r");
            } else if (*p == '\t') {
                jb_raw(j, "\\t");
            } else if (*p < 0x20) {
                snprintf(esc, sizeof(esc), "\\u%04x", *p);
                jb_raw(j, esc);
            } else {
                char one[2] = {(char)*p, 0};
                jb_raw(j, one);
            }
        }
    }
    jb_raw(j, "\"");
}

static void copy_text(char *dst, size_t cap, const uint8_t *src, size_t len)
{
    if (!cap) {
        return;
    }
    size_t n = 0;
    while (n < len && n + 1 < cap) {
        uint8_t c = src[n];
        if (c < 0x20 || c > 0x7E) {
            c = ' ';
        }
        dst[n] = (char)c;
        n++;
    }
    while (n && dst[n - 1] == ' ') {
        n--;
    }
    dst[n] = 0;
}

static void extract_part_sw(const char *ident, char *part, size_t pcap, char *sw, size_t scap)
{
    char tokens[8][32];
    size_t nt = 0;
    const char *p = ident;
    while (*p && nt < 8) {
        while (*p == ' ') {
            p++;
        }
        if (!*p) {
            break;
        }
        size_t n = 0;
        while (*p && *p != ' ' && n + 1 < sizeof(tokens[0])) {
            tokens[nt][n++] = *p++;
        }
        tokens[nt][n] = 0;
        nt++;
        while (*p && *p != ' ') {
            p++;
        }
    }
    part[0] = 0;
    sw[0] = 0;
    if (nt >= 4) {
        bool short_alpha = strlen(tokens[3]) <= 3;
        for (const char *q = tokens[3]; *q && short_alpha; q++) {
            if (!((*q >= 'A' && *q <= 'Z') || (*q >= 'a' && *q <= 'z'))) {
                short_alpha = false;
            }
        }
        int n = short_alpha ? 4 : 3;
        snprintf(part, pcap, "%s %s %s%s%s", tokens[0], tokens[1], tokens[2],
                 n == 4 ? " " : "", n == 4 ? tokens[3] : "");
        if (nt > (size_t)n) {
            snprintf(sw, scap, "%s", tokens[n]);
        }
    } else if (nt == 3) {
        snprintf(part, pcap, "%s %s %s", tokens[0], tokens[1], tokens[2]);
    }
}

static esp_err_t send_json(httpd_req_t *req, const jb_t *j, const char *status)
{
    if (!j->ok) {
        httpd_resp_set_status(req, "500 Internal Server Error");
        httpd_resp_set_type(req, "application/json");
        return httpd_resp_sendstr(req, "{\"error\":\"response buffer overflow\"}");
    }
    httpd_resp_set_status(req, status ? status : "200 OK");
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, j->buf, (ssize_t)j->len);
}

static esp_err_t send_ok(httpd_req_t *req, const char *text)
{
    char buf[128];
    snprintf(buf, sizeof(buf), "{\"ok\":true,\"message\":\"%s\"}", text);
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_sendstr(req, buf);
}

static esp_err_t send_error(httpd_req_t *req, const char *status, const char *text)
{
    char buf[192];
    snprintf(buf, sizeof(buf), "{\"error\":\"%s\"}", text);
    httpd_resp_set_status(req, status);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_sendstr(req, buf);
}

static bool active_mode(void)
{
    return ov_can_get_mode() == OV_CAN_MODE_ACTIVE;
}

static void close_live(void)
{
    if (s_live_handle >= 0) {
        ov_diag_close(s_live_handle);
        s_live_handle = -1;
    }
}

static void build_status(jb_t *j)
{
    ov_can_stats_t st;
    ov_can_get_stats(&st);
    jb_raw(j, "{");
    jb_printf(j, "\"uptime_s\":%u,", (unsigned)ov_device_info_uptime_s());
    jb_printf(j, "\"mode\":%u,\"mode_name\":", (unsigned)ov_can_get_mode());
    jb_str(j, ov_can_get_mode() == OV_CAN_MODE_ACTIVE ? "active" : "listen-only");
    jb_printf(j, ",\"can_state\":%u,\"bitrate\":%u,",
              (unsigned)st.state, (unsigned)ov_can_get_bitrate());
    jb_printf(j, "\"rx_frames\":%u,\"tx_frames\":%u,\"rx_dropped\":%u,\"bus_off_count\":%u,",
              (unsigned)st.rx_frames, (unsigned)st.tx_frames,
              (unsigned)st.rx_dropped, (unsigned)st.bus_off_count);
    jb_printf(j, "\"vbat_mv\":%u,\"pgood\":%s,\"adc_valid\":%s,",
              (unsigned)ov_device_status_vbat_mv(),
              ov_device_status_pgood() ? "true" : "false",
              ov_device_status_adc_valid() ? "true" : "false");
    jb_printf(j, "\"free_heap\":%u,\"min_free_heap\":%u,",
              (unsigned)esp_get_free_heap_size(), (unsigned)esp_get_minimum_free_heap_size());
    jb_printf(j, "\"wifi_ssid\":");
    jb_str(j, ov_web_ssid());
    jb_raw(j, "}");
}

int ov_api_status_text(char *buf, size_t cap)
{
    jb_t j;
    jb_init(&j, cap);
    if (!j.buf) {
        return -1;
    }
    build_status(&j);
    if (!j.ok) {
        jb_free(&j);
        return -1;
    }
    memcpy(buf, j.buf, j.len + 1);
    int n = (int)j.len;
    jb_free(&j);
    return n;
}

static esp_err_t api_info(httpd_req_t *req)
{
    const ov_device_info_t *info = ov_device_info_get();
    jb_t j;
    jb_init(&j, 1024);
    if (!j.buf) {
        return send_error(req, "500 Internal Server Error", "out of memory");
    }
    jb_raw(&j, "{");
    jb_raw(&j, "\"name\":\"OpenVAG\",\"hardware\":");
    jb_str(&j, info->hw_rev);
    jb_raw(&j, ",\"firmware\":");
    jb_str(&j, info->fw_ver);
    jb_raw(&j, ",\"serial\":");
    jb_str(&j, info->serial);
    jb_printf(&j, ",\"caps\":%u,\"mode\":%u,\"bitrate\":%u,\"wifi_ssid\":",
              (unsigned)info->caps, (unsigned)ov_can_get_mode(),
              (unsigned)ov_can_get_bitrate());
    jb_str(&j, ov_web_ssid());
    jb_raw(&j, ",\"wifi_password\":");
    jb_str(&j, ov_web_password());
    jb_raw(&j, ",\"ip\":\"192.168.4.1\"}");
    esp_err_t err = send_json(req, &j, "200 OK");
    jb_free(&j);
    return err;
}

static esp_err_t api_status(httpd_req_t *req)
{
    jb_t j;
    jb_init(&j, 1024);
    if (!j.buf) {
        return send_error(req, "500 Internal Server Error", "out of memory");
    }
    build_status(&j);
    esp_err_t err = send_json(req, &j, "200 OK");
    jb_free(&j);
    return err;
}

static int diag_call(int h, const uint8_t *req, size_t len, uint8_t *resp, size_t cap)
{
    return ov_diag_request(h, req, len, resp, cap, 2500);
}

static esp_err_t api_scan(httpd_req_t *req)
{
    if (!active_mode()) {
        return send_error(req, "409 Conflict", "active mode required");
    }
    if (ov_diag_aborted()) {
        return send_error(req, "409 Conflict", "aborted; re-enable active diagnostics");
    }
    jb_t j;
    jb_init(&j, 16384);
    if (!j.buf) {
        return send_error(req, "500 Internal Server Error", "out of memory");
    }
    ov_diag_lock();
    close_live();
    bool aborted = false;
    jb_raw(&j, "{\"modules\":[");
    char vin[24] = "";
    bool first = true;
    for (size_t i = 0; i < sizeof(k_modules) / sizeof(k_modules[0]); i++) {
        if (ov_diag_aborted()) {
            aborted = true;
            ESP_LOGW(TAG, "scan aborted at module index %u", (unsigned)i);
            break;
        }
        uint8_t addr = k_modules[i].addr;
        if (!first) {
            jb_raw(&j, ",");
        }
        first = false;
        jb_raw(&j, "{");
        jb_printf(&j, "\"addr\":%u,\"name\":", (unsigned)addr);
        jb_str(&j, k_modules[i].name);
        jb_raw(&j, ",\"status\":\"no response\",\"ident\":\"\",\"part\":\"\",\"sw\":\"\","
                   "\"hw\":\"\",\"coding\":\"\",\"dtcs\":[]");
        int h = ov_diag_open(addr, OV_DIAG_PROTO_TP20_KWP, 0, 0, 300);
        if (h >= 0) {
            uint8_t resp[512];
            uint8_t session[2] = {0x10, 0x89};
            int n = diag_call(h, session, sizeof(session), resp, sizeof(resp));
            if (n >= 2 && resp[0] == 0x50) {
                char ident[192] = "";
                char hw[96] = "";
                char coding[96] = "";
                uint8_t req_ident[2] = {0x1A, 0x9B};
                n = diag_call(h, req_ident, 2, resp, sizeof(resp));
                if (n >= 2 && resp[0] == 0x5A) {
                    copy_text(ident, sizeof(ident), &resp[2], (size_t)n - 2);
                }
                uint8_t req_hw[2] = {0x1A, 0x91};
                n = diag_call(h, req_hw, 2, resp, sizeof(resp));
                if (n >= 2 && resp[0] == 0x5A) {
                    copy_text(hw, sizeof(hw), &resp[2], (size_t)n - 2);
                }
                uint8_t req_coding[2] = {0x1A, 0x9A};
                n = diag_call(h, req_coding, 2, resp, sizeof(resp));
                if (n >= 2 && resp[0] == 0x5A) {
                    copy_text(coding, sizeof(coding), &resp[2], (size_t)n - 2);
                }
                if ((addr == 0x17 || addr == 0x01 || addr == 0x19) && strlen(vin) != 17) {
                    uint8_t req_vin[2] = {0x1A, 0x90};
                    n = diag_call(h, req_vin, 2, resp, sizeof(resp));
                    if (n >= 2 && resp[0] == 0x5A) {
                        char tmp[24];
                        copy_text(tmp, sizeof(tmp), &resp[2], (size_t)n - 2);
                        if (strlen(tmp) == 17) {
                            strncpy(vin, tmp, sizeof(vin) - 1);
                        }
                    }
                }
                char part[160];
                char sw[64];
                extract_part_sw(ident, part, sizeof(part), sw, sizeof(sw));
                jb_raw(&j, ",\"status\":\"ok\",\"ident\":");
                jb_str(&j, ident);
                jb_raw(&j, ",\"part\":");
                jb_str(&j, part);
                jb_raw(&j, ",\"sw\":");
                jb_str(&j, sw);
                jb_raw(&j, ",\"hw\":");
                jb_str(&j, hw);
                jb_raw(&j, ",\"coding\":");
                jb_str(&j, coding);

                uint8_t dtc_req[4] = {0x18, 0x02, 0xFF, 0x00};
                n = diag_call(h, dtc_req, sizeof(dtc_req), resp, sizeof(resp));
                if (n >= 2 && resp[0] == 0x58) {
                    ov_kwp_dtc_t dtcs[32];
                    int count = ov_kwp_parse_dtc(resp, (size_t)n, dtcs, 32);
                    if (count >= 0) {
                        jb_raw(&j, ",\"dtcs\":[");
                        for (int k = 0; k < count; k++) {
                            if (k) {
                                jb_raw(&j, ",");
                            }
                            jb_printf(&j, "{\"code\":%u,\"status\":%u}",
                                      (unsigned)dtcs[k].code, (unsigned)dtcs[k].status);
                        }
                        jb_raw(&j, "]");
                    }
                }
            } else {
                jb_raw(&j, ",\"status\":\"refused\"");
            }
            ov_diag_close(h);
        }
        jb_raw(&j, "}");
    }
    jb_raw(&j, "],\"vin\":");
    jb_str(&j, vin);
    jb_printf(&j, ",\"aborted\":%s}", aborted ? "true" : "false");
    ov_diag_unlock();
    esp_err_t err = send_json(req, &j, "200 OK");
    jb_free(&j);
    return err;
}

static int query_int(httpd_req_t *req, const char *key, int fallback)
{
    char q[128];
    char val[16];
    if (httpd_req_get_url_query_str(req, q, sizeof(q)) != ESP_OK) {
        return fallback;
    }
    if (httpd_query_key_value(q, key, val, sizeof(val)) != ESP_OK) {
        return fallback;
    }
    return atoi(val);
}

static esp_err_t api_live(httpd_req_t *req)
{
    int module = query_int(req, "module", -1);
    int group = query_int(req, "group", -1);
    if (module < 0 || group < 0) {
        return send_error(req, "400 Bad Request", "module and group required");
    }
    if (!active_mode()) {
        return send_error(req, "409 Conflict", "active mode required");
    }
    if (ov_diag_aborted()) {
        return send_error(req, "409 Conflict", "aborted; re-enable active diagnostics");
    }
    ov_diag_lock();
    if (s_live_handle < 0 || s_live_module != module || s_live_group != group) {
        close_live();
        s_live_handle = ov_diag_open((uint8_t)module, OV_DIAG_PROTO_TP20_KWP, 0, 0, 300);
        if (s_live_handle < 0) {
            ov_diag_unlock();
            return send_error(req, "502 Bad Gateway", "module did not open");
        }
        uint8_t session[2] = {0x10, 0x89};
        uint8_t resp[16];
        if (diag_call(s_live_handle, session, 2, resp, sizeof(resp)) < 2) {
            close_live();
            ov_diag_unlock();
            return send_error(req, "502 Bad Gateway", "session failed");
        }
        s_live_module = (uint8_t)module;
        s_live_group = (uint8_t)group;
    }
    uint8_t request[2] = {0x21, (uint8_t)group};
    uint8_t resp[512];
    int n = diag_call(s_live_handle, request, 2, resp, sizeof(resp));
    if (n < 2 || resp[0] != 0x61) {
        close_live();
        ov_diag_unlock();
        return send_error(req, "502 Bad Gateway", "measuring block failed");
    }
    ov_kwp_value_t values[8];
    uint8_t grp = 0;
    int count = ov_kwp_parse_measuring(resp, (size_t)n, &grp, values, 8);
    if (count < 0) {
        close_live();
        ov_diag_unlock();
        return send_error(req, "502 Bad Gateway", "measuring block parse failed");
    }
    jb_t j;
    jb_init(&j, 4096);
    if (!j.buf) {
        ov_diag_unlock();
        return send_error(req, "500 Internal Server Error", "out of memory");
    }
    jb_printf(&j, "{\"module\":%d,\"group\":%u,\"values\":[", module, (unsigned)grp);
    for (int k = 0; k < count; k++) {
        double value = 0;
        const char *unit = "";
        bool raw = false;
        bool valid = ov_kwp_decode(values[k].formula, values[k].a, values[k].b, &value, &unit, &raw);
        if (k) {
            jb_raw(&j, ",");
        }
        jb_printf(&j, "{\"formula\":%u,\"a\":%u,\"b\":%u,\"valid\":%s,\"raw\":%s,\"value\":",
                  (unsigned)values[k].formula, (unsigned)values[k].a, (unsigned)values[k].b,
                  valid ? "true" : "false", raw ? "true" : "false");
        if (valid) {
            jb_printf(&j, "%.3f", value);
        } else {
            jb_raw(&j, "null");
        }
        jb_raw(&j, ",\"unit\":");
        jb_str(&j, unit);
        jb_raw(&j, "}");
    }
    jb_raw(&j, "]}");
    ov_diag_unlock();
    esp_err_t err = send_json(req, &j, "200 OK");
    jb_free(&j);
    return err;
}

static esp_err_t api_live_stop(httpd_req_t *req)
{
    ov_diag_lock();
    close_live();
    ov_diag_unlock();
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_sendstr(req, "{\"ok\":true}");
}

static bool body_active(const char *body)
{
    const char *p = strstr(body, "\"active\"");
    if (!p) {
        return false;
    }
    p = strchr(p, ':');
    if (!p) {
        return false;
    }
    while (*p == ':' || *p == ' ' || *p == '\t') {
        p++;
    }
    return strncmp(p, "true", 4) == 0;
}

static esp_err_t api_mode(httpd_req_t *req)
{
    char body[256];
    int len = httpd_req_recv(req, body, sizeof(body) - 1);
    if (len <= 0) {
        return send_error(req, "400 Bad Request", "body required");
    }
    body[len] = 0;
    bool active = body_active(body);
    if (!active) {
        ov_diag_abort_all();
    }
    ov_diag_lock();
    if (!active) {
        close_live();
    } else {
        ov_diag_clear_abort();
    }
    esp_err_t err = ov_can_set_mode(active ? OV_CAN_MODE_ACTIVE : OV_CAN_MODE_LISTEN_ONLY);
    ov_diag_unlock();
    if (err != ESP_OK) {
        return send_error(req, "500 Internal Server Error", "CAN mode change failed");
    }
    return api_status(req);
}

static esp_err_t api_emergency(httpd_req_t *req)
{
    /* Abort first; a long scan may hold the bus lock. The abort flag unblocks it. */
    ov_diag_abort_all();
    ov_can_set_mode(OV_CAN_MODE_LISTEN_ONLY);
    return send_ok(req, "emergency stop");
}

static esp_err_t api_dtc_clear(httpd_req_t *req)
{
    char body[512];
    int len = httpd_req_recv(req, body, sizeof(body) - 1);
    if (len <= 0) {
        return send_error(req, "400 Bad Request", "body required");
    }
    body[len] = 0;
    if (!strstr(body, "CLEAR")) {
        return send_error(req, "400 Bad Request", "confirmation missing");
    }
    const char *p = strstr(body, "\"module\"");
    int module = -1;
    if (p) {
        p = strchr(p, ':');
        if (p) {
            module = atoi(p + 1);
        }
    }
    if (module < 0 || module > 0xFF) {
        return send_error(req, "400 Bad Request", "module required");
    }
    if (!active_mode()) {
        return send_error(req, "409 Conflict", "active mode required");
    }
    /* Physical-presence gate: clearing fault memory is the one destructive Wi-Fi action. */
    if (!ov_device_status_button_held()) {
        return send_error(req, "403 Forbidden", "hold the BOOT button on the adapter while clearing");
    }
    ov_diag_lock();
    close_live();
    int h = ov_diag_open((uint8_t)module, OV_DIAG_PROTO_TP20_KWP, 0, 0, 300);
    if (h < 0) {
        ov_diag_unlock();
        return send_error(req, "502 Bad Gateway", "module did not open");
    }
    uint8_t resp[64];
    uint8_t session[2] = {0x10, 0x89};
    esp_err_t result = ESP_FAIL;
    if (diag_call(h, session, 2, resp, sizeof(resp)) >= 2 && resp[0] == 0x50) {
        uint8_t clear[3] = {0x14, 0xFF, 0x00};
        int n = diag_call(h, clear, sizeof(clear), resp, sizeof(resp));
        if (n >= 1 && resp[0] == 0x54) {
            result = ESP_OK;
        }
    }
    ov_diag_close(h);
    ov_diag_unlock();
    if (result != ESP_OK) {
        return send_error(req, "502 Bad Gateway", "clear failed");
    }
    return send_ok(req, "cleared");
}

void ov_api_register(httpd_handle_t server)
{
    const httpd_uri_t uris[] = {
        {"/api/info", HTTP_GET, api_info, NULL},
        {"/api/status", HTTP_GET, api_status, NULL},
        {"/api/scan", HTTP_GET, api_scan, NULL},
        {"/api/live", HTTP_GET, api_live, NULL},
        {"/api/live/stop", HTTP_GET, api_live_stop, NULL},
        {"/api/mode", HTTP_POST, api_mode, NULL},
        {"/api/dtc/clear", HTTP_POST, api_dtc_clear, NULL},
        {"/api/emergency", HTTP_POST, api_emergency, NULL},
    };
    for (size_t i = 0; i < sizeof(uris) / sizeof(uris[0]); i++) {
        httpd_register_uri_handler(server, &uris[i]);
    }
    ESP_LOGI(TAG, "registered %u API endpoints", (unsigned)(sizeof(uris) / sizeof(uris[0])));
}
