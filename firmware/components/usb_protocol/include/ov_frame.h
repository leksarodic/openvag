#ifndef OPENVAG_FRAME_H
#define OPENVAG_FRAME_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OV_FRAME_VERSION 1u
#define OV_FRAME_MAX_BODY 4096u
#define OV_FRAME_MAX_PAYLOAD (11u + OV_FRAME_MAX_BODY)

typedef enum {
    OV_MSG_HELLO = 0x01,
    OV_MSG_HELLO_ACK = 0x81,
    OV_MSG_GET_INFO = 0x02,
    OV_MSG_INFO = 0x82,
    OV_MSG_SET_MODE = 0x03,
    OV_MSG_MODE = 0x83,
    OV_MSG_CAN_CONFIG = 0x04,
    OV_MSG_CAN_CONFIG_ACK = 0x84,
    OV_MSG_CAN_SEND = 0x05,
    OV_MSG_CAN_TX_RESULT = 0x85,
    OV_MSG_CAN_FILTER = 0x06,
    OV_MSG_CAN_FILTER_ACK = 0x86,
    OV_MSG_GET_STATUS = 0x07,
    OV_MSG_STATUS = 0x87,
    OV_MSG_DIAG_OPEN = 0x10,
    OV_MSG_DIAG_OPEN_ACK = 0x90,
    OV_MSG_DIAG_CLOSE = 0x11,
    OV_MSG_DIAG_CLOSE_ACK = 0x91,
    OV_MSG_DIAG_REQUEST = 0x12,
    OV_MSG_DIAG_RESPONSE = 0x92,
    OV_MSG_KLINE_INIT = 0x13,
    OV_MSG_KLINE_INIT_ACK = 0x93,
    OV_MSG_OTA_BEGIN = 0x20,
    OV_MSG_OTA_BEGIN_ACK = 0xA0,
    OV_MSG_OTA_DATA = 0x21,
    OV_MSG_OTA_DATA_ACK = 0xA1,
    OV_MSG_OTA_END = 0x22,
    OV_MSG_OTA_END_ACK = 0xA2,
    OV_MSG_EMERGENCY_STOP = 0x30,
    OV_MSG_EMERGENCY_STOP_ACK = 0xB0,
    OV_MSG_EVENT = 0xE0,
    OV_MSG_ERROR = 0xFF,
} ov_msg_type_t;

typedef struct {
    uint8_t version;
    uint8_t type;
    uint8_t flags;
    uint16_t seq;
    uint16_t len;
    uint8_t body[OV_FRAME_MAX_BODY];
} ov_frame_t;

/* COBS: returns encoded length, 0 on overflow. Decoded length excludes the delimiter. */
size_t ov_cobs_encode(const uint8_t *in, size_t in_len, uint8_t *out, size_t out_cap);
size_t ov_cobs_decode(const uint8_t *in, size_t in_len, uint8_t *out, size_t out_cap);

uint32_t ov_crc32(const uint8_t *data, size_t len);

/* Encode a full frame including the trailing 0x00 delimiter. Returns 0 on error. */
size_t ov_frame_encode(const ov_frame_t *frame, uint8_t *out, size_t out_cap);

/* Decode one COBS payload (without delimiter). Returns 0 on success, <0 on error. */
int ov_frame_decode(const uint8_t *in, size_t in_len, ov_frame_t *frame);

#ifdef __cplusplus
}
#endif

#endif
