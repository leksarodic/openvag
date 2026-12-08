#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "ov_frame.h"
#include "ov_isotp.h"
#include "ov_kline.h"
#include "ov_sha256.h"
#include "ov_kwp.h"
#include "ov_tp20.h"
#include "ov_uds.h"

static int failures = 0;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); failures++; } } while (0)
#define NEAR(a, b) (fabs((double)(a) - (double)(b)) < 0.01)

/* ------------------------------------------------------------------ */
static void test_crc_cobs(void)
{
    const uint8_t s[] = "123456789";
    CHECK(ov_crc32(s, 9) == 0xCBF43926u);

    uint8_t enc[64];
    uint8_t dec[64];
    const uint8_t in[] = {0x00, 0x01, 0x02, 0x00, 0x03, 0x04};
    size_t n = ov_cobs_encode(in, sizeof(in), enc, sizeof(enc));
    CHECK(n > 0);
    size_t m = ov_cobs_decode(enc, n, dec, sizeof(dec));
    CHECK(m == sizeof(in));
    CHECK(memcmp(in, dec, sizeof(in)) == 0);

    uint8_t all[300];
    for (size_t i = 0; i < sizeof(all); i++) {
        all[i] = (uint8_t)(i * 7);
    }
    n = ov_cobs_encode(all, sizeof(all), enc, sizeof(enc));
    CHECK(n == 0); /* buffer too small, must fail cleanly */
}

static void test_sha256(void)
{
    static const uint8_t abc[] = "abc";
    static const uint8_t expect[32] = {
        0xba, 0x78, 0x16, 0xbf, 0x8f, 0x01, 0xcf, 0xea, 0x41, 0x41, 0x40, 0xde, 0x5d, 0xae, 0x22, 0x23,
        0xb0, 0x03, 0x61, 0xa3, 0x96, 0x17, 0x7a, 0x9c, 0xb4, 0x10, 0xff, 0x61, 0xf2, 0x00, 0x15, 0xad,
    };
    ov_sha256_ctx_t ctx;
    uint8_t out[32];
    ov_sha256_init(&ctx);
    ov_sha256_update(&ctx, abc, 3);
    ov_sha256_final(&ctx, out);
    CHECK(memcmp(out, expect, 32) == 0);
}

static void test_frame(void)
{
    ov_frame_t f = {0};
    f.version = OV_FRAME_VERSION;
    f.type = OV_MSG_HELLO;
    f.flags = 0;
    f.seq = 0x1234;
    f.len = 5;
    memcpy(f.body, "hello", 5);

    uint8_t wire[128];
    size_t n = ov_frame_encode(&f, wire, sizeof(wire));
    CHECK(n > 0);
    CHECK(wire[n - 1] == 0x00);

    ov_frame_t g;
    CHECK(ov_frame_decode(wire, n - 1, &g) == 0);
    CHECK(g.type == OV_MSG_HELLO);
    CHECK(g.seq == 0x1234);
    CHECK(g.len == 5);
    CHECK(memcmp(g.body, "hello", 5) == 0);

    wire[4] ^= 0x01; /* corrupt */
    CHECK(ov_frame_decode(wire, n - 1, &g) != 0);
}

static void test_kwp(void)
{
    uint8_t b[16];
    CHECK(ov_kwp_build_read_dtc(b, sizeof(b)) == 4);
    const uint8_t dtc_req[] = {0x18, 0x02, 0xFF, 0x00};
    CHECK(memcmp(b, dtc_req, 4) == 0);

    const uint8_t dtc_resp[] = {0x58, 0x02, 0x46, 0x23, 0x35, 0x12, 0x34, 0x00};
    ov_kwp_dtc_t dtcs[4];
    CHECK(ov_kwp_parse_dtc(dtc_resp, sizeof(dtc_resp), dtcs, 4) == 2);
    CHECK(dtcs[0].code == 0x4623);
    CHECK(dtcs[0].status == 0x35);
    CHECK(dtcs[1].code == 0x1234);

    const uint8_t mb[] = {0x61, 0x01, 0x01, 0x00, 0x00, 0x1A, 0x32, 0x4B};
    ov_kwp_value_t vals[8];
    uint8_t group = 0;
    CHECK(ov_kwp_parse_measuring(mb, sizeof(mb), &group, vals, 8) == 2);
    CHECK(group == 1);
    double v = -1;
    const char *unit = NULL;
    bool raw = false;
    CHECK(ov_kwp_decode(vals[0].formula, vals[0].a, vals[0].b, &v, &unit, &raw));
    CHECK(NEAR(v, 0.0));
    CHECK(strcmp(unit, "rpm") == 0);
    CHECK(ov_kwp_decode(vals[1].formula, vals[1].a, vals[1].b, &v, &unit, &raw));
    CHECK(NEAR(v, 25.0));
    CHECK(strcmp(unit, "degC") == 0);

    const uint8_t neg[] = {0x7F, 0x18, 0x12};
    uint8_t nrc = 0;
    CHECK(ov_kwp_negative(neg, sizeof(neg), &nrc) == 1);
    CHECK(nrc == 0x12);
}

static void test_uds(void)
{
    uint8_t b[32];
    CHECK(ov_uds_read_did(b, sizeof(b), 0xF190) == 3);
    CHECK(b[0] == 0x22 && b[1] == 0xF1 && b[2] == 0x90);

    const uint8_t did[] = {0x62, 0xF1, 0x90, 'W', 'V', 'W'};
    uint16_t d = 0;
    const uint8_t *v = NULL;
    size_t n = 0;
    CHECK(ov_uds_parse_did(did, sizeof(did), &d, &v, &n) == 0);
    CHECK(d == 0xF190);
    CHECK(n == 3);
    CHECK(memcmp(v, "WVW", 3) == 0);

    const uint8_t dtc[] = {0x59, 0x02, 0xFF, 0x01, 0x23, 0x45, 0x2F};
    ov_uds_dtc_t out[2];
    CHECK(ov_uds_parse_dtc(dtc, sizeof(dtc), out, 2) == 1);
    CHECK(out[0].code == 0x012345);
    CHECK(out[0].status == 0x2F);
}

static void test_kline(void)
{
    uint8_t frame[32];
    const uint8_t data[] = {0x10, 0x89};
    size_t n = ov_kline_build_kwp(frame, sizeof(frame), 0x01, 0xF1, data, sizeof(data));
    CHECK(n == 6);
    CHECK(frame[0] == 0x82);
    CHECK(ov_kline_verify_kwp(frame, n));
    frame[4] ^= 1;
    CHECK(!ov_kline_verify_kwp(frame, n));
}

/* ------------------------------------------------------------------ */
typedef struct {
    uint32_t id;
    uint8_t data[8];
    uint8_t len;
} qframe_t;

typedef struct {
    qframe_t q[64];
    int head;
    int tail;
} fakebus_t;

static void q_push(fakebus_t *b, uint32_t id, const uint8_t *data, uint8_t len)
{
    int next = (b->tail + 1) % 64;
    assert(next != b->head);
    b->q[b->tail].id = id;
    b->q[b->tail].len = len;
    memcpy(b->q[b->tail].data, data, len);
    b->tail = next;
}

static int q_pop(fakebus_t *b, uint32_t id, uint8_t *data, uint8_t *len)
{
    if (b->head == b->tail) {
        return 0;
    }
    qframe_t *f = &b->q[b->head];
    if (f->id != id) {
        return 0;
    }
    *len = f->len;
    memcpy(data, f->data, f->len);
    b->head = (b->head + 1) % 64;
    return 1;
}

static int fake_send(void *user, uint32_t id, const uint8_t *data, uint8_t len)
{
    fakebus_t *b = user;
    if (id == 0x200 && len == 7 && data[0] == 0x01 && data[1] == 0xC0) {
        const uint8_t r[] = {0x00, 0xD0, 0x00, 0x03, 0x40, 0x07, 0x01};
        q_push(b, 0x201, r, sizeof(r));
    } else if (id == 0x740 && len >= 1 && data[0] == 0xA0) {
        const uint8_t r[] = {0xA1, 0x0F, 0x8A, 0xFF, 0x4A, 0xFF};
        q_push(b, 0x300, r, sizeof(r));
    } else if (id == 0x740 && len >= 1 && data[0] == 0x10) {
        const uint8_t ack = 0xB1;
        q_push(b, 0x300, &ack, 1);
        const uint8_t r[] = {0x10, 0x00, 0x02, 0x50, 0x89};
        q_push(b, 0x300, r, sizeof(r));
    } else if (id == 0x740 && len >= 1 && data[0] == 0x11) {
        const uint8_t ack = 0xB2;
        q_push(b, 0x300, &ack, 1);
        const uint8_t f1[] = {0x21, 0x00, 0x1A, 0x61, 0x01, 0x01, 0x00, 0x00};
        const uint8_t f2[] = {0x22, 0x27, 0x00, 0x00, 0x22, 0x00, 0x80, 0x1A};
        const uint8_t f3[] = {0x23, 0x32, 0x4B, 0x25, 0x02, 0x7A, 0x25, 0x00};
        const uint8_t f4[] = {0x14, 0x00, 0x25, 0x00, 0x00, 0x25, 0x00, 0x00};
        q_push(b, 0x300, f1, sizeof(f1));
        q_push(b, 0x300, f2, sizeof(f2));
        q_push(b, 0x300, f3, sizeof(f3));
        q_push(b, 0x300, f4, sizeof(f4));
    } else if (id == 0x740 && len >= 1 && data[0] == 0xA3) {
        const uint8_t r[] = {0xA1, 0x0F, 0x8A, 0xFF, 0x4A, 0xFF};
        q_push(b, 0x300, r, sizeof(r));
    } else if (id == 0x740 && len >= 1 && data[0] == 0xA8) {
        const uint8_t r = 0xA8;
        q_push(b, 0x300, &r, 1);
    }
    return 0;
}

static int fake_recv(void *user, uint32_t id, uint8_t *data, uint8_t *len, uint32_t timeout_ms)
{
    (void)timeout_ms;
    fakebus_t *b = user;
    return q_pop(b, id, data, len);
}

static void fake_delay(void *user, uint32_t ms)
{
    (void)user;
    (void)ms;
}

static void test_tp20(void)
{
    fakebus_t bus = {0};
    ov_tp20_t tp;
    ov_tp20_init(&tp, fake_send, fake_recv, fake_delay, &bus);
    CHECK(ov_tp20_open(&tp, 0x01, 300) == 0);
    CHECK(ov_tp20_is_open(&tp));
    CHECK(tp.tx_id == 0x740);
    CHECK(tp.rx_id == 0x300);
    CHECK(tp.t1_ms == 100);
    CHECK(tp.t3_ms == 10);

    uint8_t resp[64];
    const uint8_t req1[] = {0x10, 0x89};
    int n = ov_tp20_request(&tp, req1, sizeof(req1), resp, sizeof(resp), 500);
    CHECK(n == 2);
    CHECK(resp[0] == 0x50 && resp[1] == 0x89);

    const uint8_t req2[] = {0x21, 0x01};
    n = ov_tp20_request(&tp, req2, sizeof(req2), resp, sizeof(resp), 500);
    CHECK(n == 26);
    CHECK(resp[0] == 0x61 && resp[1] == 0x01);

    CHECK(ov_tp20_keepalive(&tp, 200) == 0);
    ov_tp20_close(&tp, 100);
    CHECK(!ov_tp20_is_open(&tp));
}

/* ------------------------------------------------------------------ */
typedef struct {
    qframe_t q[64];
    int head, tail;
    int fc_sent;
} isobus_t;

static void iq_push(isobus_t *b, uint32_t id, const uint8_t *data, uint8_t len)
{
    int next = (b->tail + 1) % 64;
    assert(next != b->head);
    b->q[b->tail].id = id;
    b->q[b->tail].len = len;
    memcpy(b->q[b->tail].data, data, len);
    b->tail = next;
}

static int isend(void *user, uint32_t id, const uint8_t *data, uint8_t len)
{
    (void)id;
    (void)len;
    isobus_t *b = user;
    if ((data[0] & 0xF0) == 0x30) {
        b->fc_sent++;
    }
    return 0;
}

static int irecv(void *user, uint32_t id, uint8_t *data, uint8_t *len, uint32_t timeout_ms)
{
    (void)timeout_ms;
    isobus_t *b = user;
    if (b->head == b->tail) {
        return 0;
    }
    qframe_t *f = &b->q[b->head];
    if (f->id != id) {
        return 0;
    }
    *len = f->len;
    memcpy(data, f->data, f->len);
    b->head = (b->head + 1) % 64;
    return 1;
}

static void test_isotp(void)
{
    isobus_t bus = {0};
    ov_isotp_t iso;
    ov_isotp_init(&iso, isend, irecv, fake_delay, &bus);
    ov_isotp_config(&iso, 0x7E0, 0x7E8, false, 0xAA, 0, 0);

    const uint8_t sf[] = {0x03, 0x62, 0xF1, 0x90, 0xAA, 0xAA, 0xAA, 0xAA};
    iq_push(&bus, 0x7E8, sf, 8);
    uint8_t out[64];
    int n = ov_isotp_recv(&iso, out, sizeof(out), 100);
    CHECK(n == 3);
    CHECK(out[0] == 0x62 && out[1] == 0xF1 && out[2] == 0x90);

    /* Multi-frame receive: 20 bytes, sequence 1..3. */
    uint8_t ff[8] = {0x10, 20, 0, 1, 2, 3, 4, 5};
    uint8_t cf1[8] = {0x21, 6, 7, 8, 9, 10, 11, 12};
    uint8_t cf2[8] = {0x22, 13, 14, 15, 16, 17, 18, 19};
    iq_push(&bus, 0x7E8, ff, 8);
    iq_push(&bus, 0x7E8, cf1, 8);
    iq_push(&bus, 0x7E8, cf2, 8);
    n = ov_isotp_recv(&iso, out, sizeof(out), 100);
    CHECK(n == 20);
    CHECK(out[0] == 0 && out[19] == 19);
    CHECK(bus.fc_sent == 1);
}

int main(void)
{
    test_crc_cobs();
    test_sha256();
    test_frame();
    test_kwp();
    test_uds();
    test_kline();
    test_tp20();
    test_isotp();
    if (failures) {
        printf("%d test(s) failed\n", failures);
        return 1;
    }
    printf("all firmware host tests passed\n");
    return 0;
}
