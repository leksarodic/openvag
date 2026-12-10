idf_component_register(SRCS "ov_web.c" "ov_api.c" "ov_ble.c"
                       INCLUDE_DIRS "include"
                       REQUIRES can diagnostics kwp device_info
                                esp_wifi esp_http_server esp_netif bt nvs_flash
                       EMBED_TXTFILES "web/index.html")
