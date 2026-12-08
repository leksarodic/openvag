#ifndef OPENVAG_CAN_H
#define OPENVAG_CAN_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"

#ifdef __cplusplus
extern "C" {
#endif

#define OV_CAN_MAX_FILTERS 8

typedef enum {
    OV_CAN_MODE_LISTEN_ONLY = 0,
    OV_CAN_MODE_ACTIVE = 1,
} ov_can_mode_t;

typedef struct {
    uint32_t id;
    bool ext;
    bool rtr;
    uint8_t dlc;
    uint8_t data[8];
    uint32_t timestamp_ms;
} ov_can_frame_t;

typedef struct {
    uint32_t id;
    uint32_t mask;
    bool ext;
} ov_can_filter_t;

typedef enum {
    OV_CAN_EVENT_FRAME = 1,
    OV_CAN_EVENT_STATE = 2,
    OV_CAN_EVENT_ERROR = 3,
} ov_can_event_type_t;

typedef struct {
    ov_can_event_type_t type;
    ov_can_frame_t frame;
    uint32_t value; /* bus state or error counter */
} ov_can_event_t;

esp_err_t ov_can_init(void);
esp_err_t ov_can_set_mode(ov_can_mode_t mode);
esp_err_t ov_can_configure(uint32_t bitrate, ov_can_mode_t mode);
esp_err_t ov_can_send(uint32_t id, bool ext, const uint8_t *data, uint8_t len);
esp_err_t ov_can_set_filters(const ov_can_filter_t *filters, size_t count);
ov_can_mode_t ov_can_get_mode(void);
bool ov_can_is_active(void);
uint32_t ov_can_get_bitrate(void);

QueueHandle_t ov_can_diag_queue(void);
QueueHandle_t ov_can_event_queue(void);

/* Statistics for the INFO/USB status path. */
typedef struct {
    uint32_t rx_frames;
    uint32_t tx_frames;
    uint32_t rx_dropped;
    uint32_t bus_off_count;
    uint32_t error_count;
    uint8_t state;
} ov_can_stats_t;

void ov_can_get_stats(ov_can_stats_t *out);

#ifdef __cplusplus
}
#endif

#endif
