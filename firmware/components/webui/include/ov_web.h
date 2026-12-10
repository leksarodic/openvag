#ifndef OPENVAG_WEB_H
#define OPENVAG_WEB_H

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t ov_web_init(void);
const char *ov_web_ssid(void);
const char *ov_web_password(void);

#ifdef __cplusplus
}
#endif

#endif
