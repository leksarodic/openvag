#ifndef OPENVAG_USB_H
#define OPENVAG_USB_H

#include <stdbool.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t ov_usb_init(void);
bool ov_usb_connected(void);

#ifdef __cplusplus
}
#endif

#endif
