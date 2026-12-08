#include "ov_tp20.h"

#include <string.h>

static uint16_t timing_to_ms(uint8_t v)
{
    static const uint16_t unit_ms[4] = {1, 1, 10, 100}; /* 0.1 ms is clamped to 1 ms */
    uint8_t unit = (uint8_t)(v >> 6);
    uint8_t mult = (uint8_t)(v & 0x3Fu);
    if (mult == 0) {
        return 0;
    }
    return (uint16_t)(unit_ms[unit] * mult);
}

static int send_frame(ov_tp20_t *ctx, uint32_t id, const uint8_t *data, uint8_t len)
{
    if (!ctx->send) {
        return -1;
    }
    return ctx->send(ctx->user, id, data, len);
}

static int recv_frame(ov_tp20_t *ctx, uint32_t id, uint8_t *data, uint8_t *len,
                      uint32_t timeout_ms)
{
    if (!ctx->recv) {
        return -1;
    }
    return ctx->recv(ctx->user, id, data, len, timeout_ms);
}

static void delay_ms(ov_tp20_t *ctx, uint32_t ms)
{
    if (ctx->delay && ms) {
        ctx->delay(ctx->user, ms);
    }
}

static int wait_ack(ov_tp20_t *ctx, uint8_t seq, uint32_t timeout_ms)
{
    uint32_t start = timeout_ms;
    while (start > 0) {
        uint8_t d[8] = {0};
        uint8_t n = 0;
        int r = recv_frame(ctx, ctx->rx_id, d, &n, ctx->t1_ms ? ctx->t1_ms : start);
        if (r == 0) {
            return -2;
        }
        if (r < 0) {
            return -3;
        }
        if (n == 1 && (d[0] & 0xF0u) == 0xB0u) {
            if ((d[0] & 0x0Fu) == ((seq + 1u) & 0x0Fu)) {
                return 0;
            }
            continue; /* stale ACK */
        }
        if (n == 1 && (d[0] & 0xF0u) == 0x90u) {
            continue; /* not ready, keep waiting */
        }
        /* Tolerate a module that starts sending the answer before its ACK. */
        if (n > 0) {
            memcpy(ctx->pending, d, n);
            ctx->pending_len = n;
            ctx->has_pending = true;
            return 0;
        }
        start = (start > ctx->t1_ms) ? (start - ctx->t1_ms) : 0;
    }
    return -2;
}

static int send_packet(ov_tp20_t *ctx, uint8_t op, uint8_t seq,
                       const uint8_t *data, uint8_t len)
{
    uint8_t frame[8];
    if (len > 7) {
        return -1;
    }
    frame[0] = (uint8_t)((op << 4) | (seq & 0x0Fu));
    if (len) {
        memcpy(&frame[1], data, len);
    }
    return send_frame(ctx, ctx->tx_id, frame, (uint8_t)(len + 1u));
}

void ov_tp20_init(ov_tp20_t *ctx, ov_tp20_send_fn send, ov_tp20_recv_fn recv,
                  ov_tp20_delay_fn delay, void *user)
{
    memset(ctx, 0, sizeof(*ctx));
    ctx->send = send;
    ctx->recv = recv;
    ctx->delay = delay;
    ctx->user = user;
    ctx->t1_ms = 100;
    ctx->t3_ms = 5;
    ctx->block_size = 15;
}

int ov_tp20_open(ov_tp20_t *ctx, uint8_t address, uint32_t timeout_ms)
{
    if (!ctx || !ctx->send || !ctx->recv) {
        return -1;
    }
    ov_tp20_abort(ctx);
    ctx->address = address;

    uint8_t setup[7] = {address, 0xC0, 0x00, 0x10, 0x00, 0x03, 0x01};
    if (send_frame(ctx, 0x200u, setup, sizeof(setup)) < 0) {
        return -2;
    }

    uint8_t d[8] = {0};
    uint8_t n = 0;
    int r = recv_frame(ctx, 0x200u + address, d, &n, timeout_ms);
    if (r <= 0 || n < 7 || d[0] != 0x00) {
        return -3;
    }
    if (d[1] >= 0xD6u && d[1] <= 0xD8u) {
        ctx->last_nrc = d[1];
        return -4;
    }
    if (d[1] != 0xD0u) {
        return -5;
    }
    if ((d[3] & 0x10u) || (d[5] & 0x10u)) {
        return -6;
    }
    uint32_t module_rx = (uint32_t)d[2] | ((uint32_t)(d[3] & 0x0Fu) << 8);
    uint32_t tester_tx = (uint32_t)d[4] | ((uint32_t)(d[5] & 0x0Fu) << 8);
    if (module_rx == 0 || tester_tx == 0 || module_rx > 0x7FFu || tester_tx > 0x7FFu) {
        return -7;
    }
    ctx->rx_id = module_rx;
    ctx->tx_id = tester_tx;

    uint8_t params[6] = {0xA0, 0x0F, 0x8A, 0xFF, 0x32, 0xFF};
    if (send_frame(ctx, ctx->tx_id, params, sizeof(params)) < 0) {
        return -8;
    }
    memset(d, 0, sizeof(d));
    n = 0;
    r = recv_frame(ctx, ctx->rx_id, d, &n, timeout_ms);
    if (r <= 0 || n < 1 || d[0] != 0xA1u) {
        return -9;
    }
    if (n >= 6) {
        ctx->block_size = d[1] ? d[1] : 15;
        uint16_t t1 = timing_to_ms(d[2]);
        uint16_t t3 = timing_to_ms(d[4]);
        if (t1 >= 10 && t1 <= 1000) {
            ctx->t1_ms = t1;
        }
        if (t3 >= 1 && t3 <= 100) {
            ctx->t3_ms = t3;
        }
    }
    ctx->tx_seq = 0;
    ctx->rx_seq = 0;
    ctx->open = true;
    return 0;
}

int ov_tp20_request(ov_tp20_t *ctx, const uint8_t *req, size_t req_len,
                    uint8_t *resp, size_t resp_cap, uint32_t timeout_ms)
{
    if (!ctx || !ctx->open || !req || req_len > OV_TP20_MAX_PAYLOAD || !resp) {
        return -1;
    }
    ctx->has_pending = false;
    ctx->pending_len = 0;

    size_t offset = 0;
    uint8_t first[7];
    size_t first_len;

    if (req_len > 5) {
        first[0] = (uint8_t)(req_len >> 8);
        first[1] = (uint8_t)(req_len & 0xFFu);
        memcpy(&first[2], req, 5);
        first_len = 7;
        offset = 5;
    } else {
        first[0] = (uint8_t)(req_len >> 8);
        first[1] = (uint8_t)(req_len & 0xFFu);
        memcpy(&first[2], req, req_len);
        first_len = 2 + req_len;
        offset = req_len;
    }

    bool last = (offset >= req_len);
    uint8_t seq = ctx->tx_seq;
    if (send_packet(ctx, last ? 1 : 0, seq, first, (uint8_t)first_len) < 0) {
        return -2;
    }
    int ack = wait_ack(ctx, seq, timeout_ms);
    if (ack < 0) {
        return -3;
    }
    ctx->tx_seq = (uint8_t)((seq + 1u) & 0x0Fu);
    delay_ms(ctx, ctx->t3_ms);

    while (offset < req_len) {
        size_t chunk = req_len - offset;
        if (chunk > 7) {
            chunk = 7;
        }
        seq = ctx->tx_seq;
        last = ((offset + chunk) >= req_len);
        if (send_packet(ctx, last ? 1 : 0, seq, &req[offset], (uint8_t)chunk) < 0) {
            return -4;
        }
        offset += chunk;
        ack = wait_ack(ctx, seq, timeout_ms);
        if (ack < 0) {
            return -5;
        }
        ctx->tx_seq = (uint8_t)((seq + 1u) & 0x0Fu);
        delay_ms(ctx, ctx->t3_ms);
    }

    /* Receive the response. */
    size_t out = 0;
    uint32_t total = 0;
    bool first_frame = true;
    uint8_t expected_seq = ctx->rx_seq;

    for (;;) {
        uint8_t d[8] = {0};
        uint8_t n = 0;
        int r;
        if (ctx->has_pending) {
            memcpy(d, ctx->pending, ctx->pending_len);
            n = ctx->pending_len;
            ctx->has_pending = false;
            r = 1;
        } else {
            r = recv_frame(ctx, ctx->rx_id, d, &n, ctx->t1_ms ? ctx->t1_ms : timeout_ms);
        }
        if (r == 0) {
            return -6;
        }
        if (r < 0) {
            return -7;
        }
        if (n == 0) {
            continue;
        }
        if (n == 1 && ((d[0] & 0xF0u) == 0xB0u || (d[0] & 0xF0u) == 0x90u)) {
            continue; /* stray ACK */
        }
        if ((d[0] & 0x0Fu) != expected_seq) {
            return -8;
        }
        uint8_t op = (uint8_t)(d[0] >> 4);
        bool ack_req = (op == 0 || op == 1);
        bool is_last = (op == 1 || op == 3);

        if (first_frame) {
            if (n < 3) {
                return -9;
            }
            total = ((uint32_t)d[1] << 8) | d[2];
            if (total > resp_cap || total > OV_TP20_MAX_PAYLOAD) {
                return -10;
            }
            size_t payload_len = (size_t)n - 3u;
            if (payload_len > total) {
                payload_len = total;
            }
            memcpy(resp, &d[3], payload_len);
            out = payload_len;
            first_frame = false;
        } else {
            size_t payload_len = (size_t)n - 1u;
            if (payload_len > total - out) {
                payload_len = total - out;
            }
            memcpy(&resp[out], &d[1], payload_len);
            out += payload_len;
        }

        if (ack_req) {
            uint8_t ack_frame = (uint8_t)(0xB0u | ((expected_seq + 1u) & 0x0Fu));
            if (send_frame(ctx, ctx->tx_id, &ack_frame, 1) < 0) {
                return -11;
            }
        }
        ctx->rx_seq = (uint8_t)((expected_seq + 1u) & 0x0Fu);
        if (is_last) {
            break;
        }
        expected_seq = ctx->rx_seq;
        if (out >= total) {
            break;
        }
    }
    return (int)out;
}

int ov_tp20_keepalive(ov_tp20_t *ctx, uint32_t timeout_ms)
{
    if (!ctx || !ctx->open) {
        return -1;
    }
    uint8_t cmd = 0xA3;
    if (send_frame(ctx, ctx->tx_id, &cmd, 1) < 0) {
        return -2;
    }
    uint8_t d[8] = {0};
    uint8_t n = 0;
    int r = recv_frame(ctx, ctx->rx_id, d, &n, timeout_ms);
    if (r <= 0 || n < 1 || d[0] != 0xA1u) {
        return -3;
    }
    return 0;
}

void ov_tp20_close(ov_tp20_t *ctx, uint32_t timeout_ms)
{
    if (!ctx || !ctx->open) {
        return;
    }
    uint8_t cmd = 0xA8;
    (void)send_frame(ctx, ctx->tx_id, &cmd, 1);
    uint8_t d[8] = {0};
    uint8_t n = 0;
    (void)recv_frame(ctx, ctx->rx_id, d, &n, timeout_ms);
    ctx->open = false;
    ctx->has_pending = false;
}

void ov_tp20_abort(ov_tp20_t *ctx)
{
    if (!ctx) {
        return;
    }
    ctx->open = false;
    ctx->has_pending = false;
    ctx->pending_len = 0;
    ctx->tx_seq = 0;
    ctx->rx_seq = 0;
}
