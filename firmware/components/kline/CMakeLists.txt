idf_component_register(SRCS "ov_kline.c" "ov_kline_fw.c"
                       INCLUDE_DIRS "include"
                       REQUIRES driver esp_driver_uart esp_driver_gpio)
