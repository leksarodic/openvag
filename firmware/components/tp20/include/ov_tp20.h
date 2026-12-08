#ifndef OPENVAG_TP20_H
#define OPENVAG_TP20_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OV_TP20_MAX_PAYLOAD 4095u

typedef int (*ov_tp20_send_fn)(void *user, uint32_t id, const uint8_t *data, uint8_t len);
/* Return 1 on a frame with the requested id, 0 on timeout, <0 on abort/error. */
typedef int (*ov_tp20_recv_fn)(void *user, uint32_t id, uint8_t *data, uint8_t *len,
                               uint32_t timeout_ms);
typedef void (*ov_tp20_delay_fn)(void *user, uint32_t ms);

typedef struct {
    ov_tp20_send_fn send;
    ov_tp20_recv_fn recv;
    ov_tp20_delay_fn delay;
    void *user;

    uint8_t address;
    uint32_t tx_id; /* tester -> module */
    uint32_t rx_id; /* module -> tester */
    uint8_t block_size;
    uint16_t t1_ms;
    uint16_t t3_ms;
    bool open;
    uint8_t last_nrc;

    uint8_t tx_seq;
    uint8_t rx_seq;

    /* A data frame that arrived while we were waiting for an ACK. */
    bool has_pending;
    uint8_t pending[8];
    uint8_t pending_len;
} ov_tp20_t;

void ov_tp20_init(ov_tp20_t *ctx, ov_tp20_send_fn send, ov_tp20_recv_fn recv,
                  ov_tp20_delay_fn delay, void *user);

int ov_tp20_open(ov_tp20_t *ctx, uint8_t address, uint32_t timeout_ms);
int ov_tp20_request(ov_tp20_t *ctx, const uint8_t *req, size_t req_len,
                    uint8_t *resp, size_t resp_cap, uint32_t timeout_ms);
int ov_tp20_keepalive(ov_tp20_t *ctx, uint32_t timeout_ms);
void ov_tp20_close(ov_tp20_t *ctx, uint32_t timeout_ms);
void ov_tp20_abort(ov_tp20_t *ctx);

static inline bool ov_tp20_is_open(const ov_tp20_t *ctx)
{
    return ctx && ctx->open;
}

#ifdef __cplusplus
}
#endif

#endif
