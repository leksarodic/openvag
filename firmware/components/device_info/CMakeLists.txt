idf_component_register(SRCS "ov_device_info.c" "ov_device_status.c"
                       INCLUDE_DIRS "include"
                       REQUIRES esp_app_format esp_timer esp_adc esp_driver_gpio)
