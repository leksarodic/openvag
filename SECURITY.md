# Security Policy

## Scope

This project includes firmware, desktop software and hardware that connect to a vehicle. Security
issues include, but are not limited to:

- arbitrary code execution on the adapter or host;
- OTA image substitution or rollback bypass;
- exposure of vehicle data or credentials;
- unintended transmission on the vehicle bus;
- bypass of the read-only/write-disabled policy;
- supply-chain or dependency compromise.

## Reporting

Do not open a public issue for a vulnerability that could cause vehicle damage, injury or data
exposure. Contact the maintainer privately (see the repository profile) with:

- affected version/commit;
- hardware revision;
- reproduction steps;
- impact assessment;
- any suggested fix.

We will acknowledge within 7 days and coordinate disclosure.

## Security model and limitations

- The adapter is a local USB device. It also starts a local Wi-Fi AP with an HTTP server and a
  BLE GATT service. The AP is WPA2-protected with a MAC-derived password and has **no station
  mode, no internet, no port forwarding and no OTA endpoint**. Anyone who joins the AP can enable
  active diagnostics. The AP password is derived from the broadcast SSID, so it is **not a
  secret**; do not use the AP near untrusted people. Fault-code clear over Wi-Fi additionally
  requires the physical BOOT button. BLE cannot enable active mode.
- The AP credentials are derived from the device MAC and are printed to the UART log. They are
  not a strong secret; change them in a fork if the deployment needs that.
- The desktop application is offline by default and stores logs locally.
- OTA images are accepted only over the local USB link; Rev A does **not** implement signed
  images or secure boot. Do not deploy it in an untrusted environment. Production units should
  enable secure boot, flash encryption and signed OTA.
- The ESP32-S3 ROM downloader is available via BOOT + RESET. Physical access to the device is
  therefore equivalent to firmware write access unless secure boot is enabled.
- The simulator and test tools are development-only and must not be connected to a vehicle.

## Out of scope

- Attacks requiring physical destruction of the device.
- Vehicle manufacturer systems unrelated to the diagnostic adapter.
- Issues in third-party dependencies that are already fixed upstream; report them upstream and
  notify us if they affect OpenVAG.
