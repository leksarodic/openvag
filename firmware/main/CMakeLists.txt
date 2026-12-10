idf_component_register(SRCS "main.c"
                       INCLUDE_DIRS "."
                       REQUIRES storage device_info can diagnostics usb_protocol
                                kline webui driver esp_driver_gpio esp_timer app_update)
