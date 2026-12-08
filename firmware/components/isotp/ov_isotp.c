#include "ov_isotp.h"

#include <string.h>

static void pad_frame(const ov_isotp_t *ctx, uint8_t *frame, uint8_t used)
{
    if (ctx->pad && used < 8) {
        memset(&frame[used], ctx->pad, 8u - used);
    }
}

static int send_frame(ov_isotp_t *ctx, const uint8_t *data, uint8_t len)
{
    if (!ctx->send) {
        return -1;
    }
    return ctx->send(ctx->user, ctx->tx_id, data, len);
}

static int recv_frame(ov_isotp_t *ctx, uint8_t *data, uint8_t *len, uint32_t timeout_ms)
{
    if (!ctx->recv) {
        return -1;
    }
    return ctx->recv(ctx->user, ctx->rx_id, data, len, timeout_ms);
}

static void delay_ms(ov_isotp_t *ctx, uint32_t ms)
{
    if (ctx->delay && ms) {
        ctx->delay(ctx->user, ms);
    }
}

static uint8_t stmin_to_ms(uint8_t stmin)
{
    if (stmin <= 0x7F) {
        return stmin;
    }
    if (stmin >= 0xF1 && stmin <= 0xF9) {
        return 1; /* 100-900 us, round up */
    }
    return 0x7F;
}

void ov_isotp_init(ov_isotp_t *ctx, ov_isotp_send_fn send, ov_isotp_recv_fn recv,
                   ov_isotp_delay_fn delay, void *user)
{
    memset(ctx, 0, sizeof(*ctx));
    ctx->send = send;
    ctx->recv = recv;
    ctx->delay = delay;
    ctx->user = user;
    ctx->pad = 0x00;
    ctx->block_size = 0;
    ctx->stmin_ms = 0;
    ctx->timeout_ms = 1000;
}

void ov_isotp_config(ov_isotp_t *ctx, uint32_t tx_id, uint32_t rx_id, bool ext,
                     uint8_t pad, uint8_t block_size, uint8_t stmin_ms)
{
    ctx->tx_id = tx_id;
    ctx->rx_id = rx_id;
    ctx->ext = ext;
    ctx->pad = pad;
    ctx->block_size = block_size;
    ctx->stmin_ms = stmin_ms;
}

static int wait_flow_control(ov_isotp_t *ctx, uint32_t timeout_ms, uint8_t *bs, uint8_t *st)
{
    uint32_t remaining = timeout_ms ? timeout_ms : ctx->timeout_ms;
    while (remaining > 0) {
        uint8_t d[8] = {0};
        uint8_t n = 0;
        int r = recv_frame(ctx, d, &n, remaining);
        if (r == 0) {
            return -2;
        }
        if (r < 0) {
            return -3;
        }
        if (n < 2 || (d[0] & 0xF0u) != 0x30u) {
            continue;
        }
        uint8_t fs = d[0] & 0x0Fu;
        if (fs == 0x1) { /* WAIT */
            if (n >= 3) {
                remaining = (uint32_t)d[2] * 10u;
                if (remaining == 0) {
                    remaining = 100;
                }
            }
            continue;
        }
        if (fs == 0x2) {
            return -4; /* overflow */
        }
        if (fs != 0x0) {
            return -5;
        }
        *bs = n >= 3 ? d[1] : 0;
        *st = n >= 3 ? d[2] : 0;
        return 0;
    }
    return -2;
}

int ov_isotp_send(ov_isotp_t *ctx, const uint8_t *data, size_t len, uint32_t timeout_ms)
{
    if (!ctx || !data || len > OV_ISOTP_MAX_PAYLOAD) {
        return -1;
    }
    uint8_t frame[8] = {0};

    if (len <= 7) {
        frame[0] = (uint8_t)len;
        memcpy(&frame[1], data, len);
        pad_frame(ctx, frame, (uint8_t)(len + 1u));
        return send_frame(ctx, frame, 8) < 0 ? -2 : (int)len;
    }

    size_t offset = 0;
    if (len <= 0xFFFu) {
        frame[0] = (uint8_t)(0x10u | ((len >> 8) & 0x0Fu));
        frame[1] = (uint8_t)(len & 0xFFu);
        memcpy(&frame[2], data, 6);
        offset = 6;
    } else {
        frame[0] = 0x10;
        frame[1] = 0x00;
        frame[2] = (uint8_t)(len >> 24);
        frame[3] = (uint8_t)(len >> 16);
        frame[4] = (uint8_t)(len >> 8);
        frame[5] = (uint8_t)(len);
        memcpy(&frame[6], data, 2);
        offset = 2;
    }
    pad_frame(ctx, frame, 8);
    if (send_frame(ctx, frame, 8) < 0) {
        return -2;
    }

    uint8_t bs = 0;
    uint8_t st = 0;
    int r = wait_flow_control(ctx, timeout_ms, &bs, &st);
    if (r < 0) {
        return r;
    }
    uint8_t sn = 1;
    uint8_t block_count = 0;
    uint8_t stmin = stmin_to_ms(st);

    while (offset < len) {
        size_t chunk = len - offset;
        if (chunk > 7) {
            chunk = 7;
        }
        frame[0] = (uint8_t)(0x20u | (sn & 0x0Fu));
        memcpy(&frame[1], &data[offset], chunk);
        pad_frame(ctx, frame, (uint8_t)(chunk + 1u));
        if (send_frame(ctx, frame, 8) < 0) {
            return -3;
        }
        offset += chunk;
        sn = (uint8_t)((sn + 1u) & 0x0Fu);
        block_count++;
        if (offset < len) {
            delay_ms(ctx, stmin);
            if (bs && block_count >= bs) {
                r = wait_flow_control(ctx, timeout_ms, &bs, &st);
                if (r < 0) {
                    return r;
                }
                stmin = stmin_to_ms(st);
                block_count = 0;
            }
        }
    }
    return (int)len;
}

int ov_isotp_recv(ov_isotp_t *ctx, uint8_t *buf, size_t cap, uint32_t timeout_ms)
{
    if (!ctx || !buf) {
        return -1;
    }
    uint32_t remaining = timeout_ms ? timeout_ms : ctx->timeout_ms;
    uint8_t d[8] = {0};
    uint8_t n = 0;
    int r = recv_frame(ctx, d, &n, remaining);
    if (r == 0) {
        return -2;
    }
    if (r < 0) {
        return -3;
    }
    if (n == 0) {
        return -2;
    }
    uint8_t pci = d[0] & 0xF0u;
    if (pci == 0x00u) {
        size_t len = d[0] & 0x0Fu;
        if (len == 0 && n >= 2) {
            len = d[1];
            if (len > cap || len + 2u > n) {
                return -4;
            }
            memcpy(buf, &d[2], len);
            return (int)len;
        }
        if (len > cap || len + 1u > n) {
            return -4;
        }
        memcpy(buf, &d[1], len);
        return (int)len;
    }
    if (pci != 0x10u) {
        return -5;
    }
    size_t total = ((size_t)(d[0] & 0x0Fu) << 8) | d[1];
    size_t offset = 0;
    if (total == 0) {
        if (n < 6) {
            return -4;
        }
        total = ((size_t)d[2] << 24) | ((size_t)d[3] << 16) |
                ((size_t)d[4] << 8) | d[5];
        if (total > cap || total > OV_ISOTP_MAX_PAYLOAD) {
            return -4;
        }
        size_t chunk = n - 6u;
        if (chunk > total) {
            chunk = total;
        }
        memcpy(buf, &d[6], chunk);
        offset = chunk;
    } else {
        if (total > cap || total > OV_ISOTP_MAX_PAYLOAD) {
            return -4;
        }
        size_t chunk = n - 2u;
        if (chunk > total) {
            chunk = total;
        }
        memcpy(buf, &d[2], chunk);
        offset = chunk;
    }

    uint8_t fc[8] = {0x30, ctx->block_size, ctx->stmin_ms, 0, 0, 0, 0, 0};
    pad_frame(ctx, fc, 3);
    if (send_frame(ctx, fc, 8) < 0) {
        return -6;
    }

    uint8_t sn = 1;
    uint8_t block_count = 0;
    while (offset < total) {
        uint8_t expect = (uint8_t)(0x20u | (sn & 0x0Fu));
        if (recv_frame(ctx, d, &n, ctx->timeout_ms) <= 0) {
            return -7;
        }
        if (n < 1 || d[0] != expect) {
            return -8;
        }
        size_t chunk = n - 1u;
        if (chunk > total - offset) {
            chunk = total - offset;
        }
        if (chunk > cap - offset) {
            return -4;
        }
        memcpy(&buf[offset], &d[1], chunk);
        offset += chunk;
        sn = (uint8_t)((sn + 1u) & 0x0Fu);
        block_count++;
        if (ctx->block_size && block_count >= ctx->block_size && offset < total) {
            fc[0] = 0x30;
            if (send_frame(ctx, fc, 8) < 0) {
                return -6;
            }
            block_count = 0;
        }
    }
    return (int)total;
}
