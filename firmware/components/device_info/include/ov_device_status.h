#ifndef OPENVAG_DEVICE_STATUS_H
#define OPENVAG_DEVICE_STATUS_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Initialize the VBAT ADC and PGOOD GPIO. Safe to call once at boot. */
void ov_device_status_init(void);
uint16_t ov_device_status_vbat_mv(void);
bool ov_device_status_adc_valid(void);
bool ov_device_status_pgood(void);
/* True while the BOOT button (GPIO0) is held. Used as a physical-presence gate. */
bool ov_device_status_button_held(void);

#ifdef __cplusplus
}
#endif

#endif
