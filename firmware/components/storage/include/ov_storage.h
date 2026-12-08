#ifndef OPENVAG_STORAGE_H
#define OPENVAG_STORAGE_H

#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t ov_storage_init(void);
esp_err_t ov_storage_get_u32(const char *key, uint32_t *value);
esp_err_t ov_storage_set_u32(const char *key, uint32_t value);

#ifdef __cplusplus
}
#endif

#endif
