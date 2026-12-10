#ifndef OPENVAG_API_H
#define OPENVAG_API_H

#include <stddef.h>

#include "esp_err.h"
#include "esp_http_server.h"

#ifdef __cplusplus
extern "C" {
#endif

void ov_api_register(httpd_handle_t server);
int ov_api_status_text(char *buf, size_t cap);

#ifdef __cplusplus
}
#endif

#endif
