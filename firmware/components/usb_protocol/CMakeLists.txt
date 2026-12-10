idf_component_register(SRCS "ov_frame.c" "ov_sha256.c" "ov_usb.c"
                       INCLUDE_DIRS "include"
                       REQUIRES can diagnostics device_info kline
                                esp_driver_usb_serial_jtag esp_driver_gpio esp_adc esp_timer
                                app_update)
