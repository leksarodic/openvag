#include "ov_frame.h"

#include <string.h>

#define COBS_MAX_OVERHEAD(len) ((len) + (len) / 254u + 1u)

uint32_t ov_crc32(const uint8_t *data, size_t len)
{
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int b = 0; b < 8; b++) {
            crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t)(-(int32_t)(crc & 1u)));
        }
    }
    return ~crc;
}

size_t ov_cobs_encode(const uint8_t *in, size_t in_len, uint8_t *out, size_t out_cap)
{
    if (!in || !out || out_cap < COBS_MAX_OVERHEAD(in_len)) {
        return 0;
    }
    size_t read = 0;
    size_t write = 1;
    size_t code_idx = 0;
    uint8_t code = 1;

    while (read < in_len) {
        if (in[read] == 0) {
            out[code_idx] = code;
            code = 1;
            code_idx = write++;
            read++;
        } else {
            out[write++] = in[read++];
            code++;
            if (code == 0xFF) {
                out[code_idx] = code;
                code = 1;
                code_idx = write++;
            }
        }
    }
    out[code_idx] = code;
    return write;
}

size_t ov_cobs_decode(const uint8_t *in, size_t in_len, uint8_t *out, size_t out_cap)
{
    if (!in || !out || in_len == 0) {
        return 0;
    }
    size_t read = 0;
    size_t write = 0;
    while (read < in_len) {
        uint8_t code = in[read++];
        if (code == 0) {
            return 0;
        }
        for (uint8_t i = 1; i < code; i++) {
            if (read >= in_len || write >= out_cap) {
                return 0;
            }
            out[write++] = in[read++];
        }
        if (code < 0xFF && read < in_len) {
            if (write >= out_cap) {
                return 0;
            }
            out[write++] = 0;
        }
    }
    return write;
}

size_t ov_frame_encode(const ov_frame_t *frame, uint8_t *out, size_t out_cap)
{
    if (!frame || !out || frame->version != OV_FRAME_VERSION ||
        frame->len > OV_FRAME_MAX_BODY) {
        return 0;
    }
    uint8_t payload[OV_FRAME_MAX_PAYLOAD];
    size_t n = 0;
    payload[n++] = frame->version;
    payload[n++] = frame->type;
    payload[n++] = frame->flags;
    payload[n++] = (uint8_t)(frame->seq & 0xFFu);
    payload[n++] = (uint8_t)(frame->seq >> 8);
    payload[n++] = (uint8_t)(frame->len & 0xFFu);
    payload[n++] = (uint8_t)(frame->len >> 8);
    if (frame->len) {
        memcpy(&payload[n], frame->body, frame->len);
        n += frame->len;
    }
    uint32_t crc = ov_crc32(payload, n);
    payload[n++] = (uint8_t)(crc & 0xFFu);
    payload[n++] = (uint8_t)((crc >> 8) & 0xFFu);
    payload[n++] = (uint8_t)((crc >> 16) & 0xFFu);
    payload[n++] = (uint8_t)((crc >> 24) & 0xFFu);

    if (out_cap < COBS_MAX_OVERHEAD(n) + 1u) {
        return 0;
    }
    size_t encoded = ov_cobs_encode(payload, n, out, out_cap - 1u);
    if (encoded == 0) {
        return 0;
    }
    out[encoded++] = 0x00;
    return encoded;
}

int ov_frame_decode(const uint8_t *in, size_t in_len, ov_frame_t *frame)
{
    if (!in || !frame || in_len == 0) {
        return -1;
    }
    uint8_t payload[OV_FRAME_MAX_PAYLOAD];
    size_t n = ov_cobs_decode(in, in_len, payload, sizeof(payload));
    if (n < 11) {
        return -2;
    }
    if (payload[0] != OV_FRAME_VERSION) {
        return -3;
    }
    uint16_t body_len = (uint16_t)payload[5] | ((uint16_t)payload[6] << 8);
    if (body_len > OV_FRAME_MAX_BODY) {
        return -4;
    }
    if (n != (size_t)body_len + 11u) {
        return -5;
    }
    uint32_t want = ov_crc32(payload, n - 4u);
    uint32_t got = (uint32_t)payload[n - 4u] | ((uint32_t)payload[n - 3u] << 8) |
                   ((uint32_t)payload[n - 2u] << 16) | ((uint32_t)payload[n - 1u] << 24);
    if (want != got) {
        return -6;
    }
    frame->version = payload[0];
    frame->type = payload[1];
    frame->flags = payload[2];
    frame->seq = (uint16_t)payload[3] | ((uint16_t)payload[4] << 8);
    frame->len = body_len;
    if (body_len) {
        memcpy(frame->body, &payload[7], body_len);
    }
    return 0;
}
