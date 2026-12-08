# Contributing

OpenVAG is an independent community project. Contributions are welcome, but automotive safety
and evidence quality come first.

## Ground rules

- Do not include proprietary VCDS files, label databases, MCD databases, manufacturer repair
  data, ECU flash images, immobilizer data or security-access algorithms.
- Do not add write operations (coding, adaptation, basic settings, output tests) without an ADR,
  a bench test plan and a real-vehicle test plan.
- Keep the hardware and software modular. Protocol layers must have host tests.
- Every diagnostic definition in the vehicle database needs a source and a verification level.
- Do not claim real-vehicle compatibility from simulator tests.
- Never commit secrets, API keys, credentials or personal data.

## Development setup

See `docs/firmware-installation.md` and `docs/desktop-installation.md`.

Quick checks:

```bash
# Firmware host protocol tests
cd firmware
clang -std=c11 -Wall -Wextra -Werror \
  -Icomponents/usb_protocol/include -Icomponents/tp20/include \
  -Icomponents/isotp/include -Icomponents/kwp/include \
  -Icomponents/uds/include -Icomponents/kline/include \
  test/test_main.c components/usb_protocol/ov_frame.c \
  components/usb_protocol/ov_sha256.c components/tp20/ov_tp20.c \
  components/isotp/ov_isotp.c components/kwp/ov_kwp.c \
  components/uds/ov_uds.c components/kline/ov_kline.c \
  -o /tmp/openvag_host_tests -lm
/tmp/openvag_host_tests

# Desktop tests
cd desktop
python -m pytest -q

# Firmware build
cd firmware
. $IDF_PATH/export.sh
idf.py build
```

## Pull requests

1. Explain the problem and the evidence.
2. Add or update tests.
3. Update `PROJECT_STATUS.md` and the relevant docs.
4. For hardware changes, regenerate ERC/DRC and include the reports.
5. For protocol changes, update the shared test vectors and the desktop implementation.

## Commit style

Use short imperative subjects, e.g. `feat(tp20): handle WAIT flow-control`. Keep generated
manufacturing files in their own commits so they are easy to review.

## Licensing

By contributing, you agree that your contribution is licensed under the component's license
(GPL-3.0-or-later for firmware/desktop, CERN-OHL-S-2.0 for hardware, CC BY-SA 4.0 for docs).
