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

- The adapter is a local USB device. There is no network service in the firmware.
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
