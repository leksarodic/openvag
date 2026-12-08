#ifndef OPENVAG_ISOTP_H
#define OPENVAG_ISOTP_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OV_ISOTP_MAX_PAYLOAD 4095u

typedef int (*ov_isotp_send_fn)(void *user, uint32_t id, const uint8_t *data, uint8_t len);
typedef int (*ov_isotp_recv_fn)(void *user, uint32_t id, uint8_t *data, uint8_t *len,
                                uint32_t timeout_ms);
typedef void (*ov_isotp_delay_fn)(void *user, uint32_t ms);

typedef struct {
    ov_isotp_send_fn send;
    ov_isotp_recv_fn recv;
    ov_isotp_delay_fn delay;
    void *user;
    uint32_t tx_id;
    uint32_t rx_id;
    bool ext;
    uint8_t pad;
    uint8_t block_size;
    uint8_t stmin_ms;
    uint16_t timeout_ms;
} ov_isotp_t;

void ov_isotp_init(ov_isotp_t *ctx, ov_isotp_send_fn send, ov_isotp_recv_fn recv,
                   ov_isotp_delay_fn delay, void *user);
void ov_isotp_config(ov_isotp_t *ctx, uint32_t tx_id, uint32_t rx_id, bool ext,
                     uint8_t pad, uint8_t block_size, uint8_t stmin_ms);

int ov_isotp_send(ov_isotp_t *ctx, const uint8_t *data, size_t len, uint32_t timeout_ms);
int ov_isotp_recv(ov_isotp_t *ctx, uint8_t *buf, size_t cap, uint32_t timeout_ms);

#ifdef __cplusplus
}
#endif

#endif
