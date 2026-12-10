#include "ov_device_status.h"

#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"

static adc_oneshot_unit_handle_t s_adc;
static bool s_adc_ready;

void ov_device_status_init(void)
{
    adc_oneshot_unit_init_cfg_t init = {
        .unit_id = ADC_UNIT_1,
    };
    if (adc_oneshot_new_unit(&init, &s_adc) == ESP_OK) {
        adc_oneshot_chan_cfg_t ch = {
            .atten = ADC_ATTEN_DB_12,
            .bitwidth = ADC_BITWIDTH_DEFAULT,
        };
        s_adc_ready = adc_oneshot_config_channel(s_adc, ADC_CHANNEL_0, &ch) == ESP_OK;
    }
    gpio_config_t io = {
        .pin_bit_mask = 1ULL << 7,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&io);

    gpio_config_t btn = {
        .pin_bit_mask = 1ULL << 0,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&btn);
}

uint16_t ov_device_status_vbat_mv(void)
{
    if (!s_adc_ready) {
        return 0;
    }
    int raw = 0;
    if (adc_oneshot_read(s_adc, ADC_CHANNEL_0, &raw) != ESP_OK) {
        return 0;
    }
    /* 12 dB attenuation, 12-bit. Divider is 150k/10k (16:1). Uncalibrated. */
    uint32_t mv = (uint32_t)((raw * 3100u / 4095u) * 16u);
    return (uint16_t)(mv > 0xFFFFu ? 0xFFFFu : mv);
}

bool ov_device_status_adc_valid(void)
{
    return s_adc_ready;
}

bool ov_device_status_pgood(void)
{
    return gpio_get_level(GPIO_NUM_7) != 0;
}

bool ov_device_status_button_held(void)
{
    return gpio_get_level(GPIO_NUM_0) == 0;
}
