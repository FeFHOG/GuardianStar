from maix import pinmap, uart, i2c, gpio, err

# 1. 配置 UART4 用于 ATGM332D
err.check_raise(pinmap.set_pin_function("A21", "UART4_TX"), "UART4 TX failed")
err.check_raise(pinmap.set_pin_function("A22", "UART4_RX"), "UART4 RX failed")
gps_uart = uart.UART("/dev/ttyS4", 9600)  # ATGM332D 常见默认波特率 9600

# 2. 配置 I2C7 用于 QMC5883L
err.check_raise(pinmap.set_pin_function("A8", "I2C7_SCL"), "I2C7 SCL failed")
err.check_raise(pinmap.set_pin_function("A9", "I2C7_SDA"), "I2C7 SDA failed")
compass_i2c = i2c.I2C(7, i2c.Mode.MASTER)

# 3. 配置 GPIO 用于 DHT11 (A28) 和 HC-SR04 (B2, B3)
err.check_raise(pinmap.set_pin_function("A28", "GPIOA28"), "A28 GPIO failed")
err.check_raise(pinmap.set_pin_function("B2", "GPIOB2"), "B2 GPIO failed")
err.check_raise(pinmap.set_pin_function("B3", "GPIOB3"), "B3 GPIO failed")
dht_pin = gpio.GPIO("GPIOA28", gpio.Mode.OUT)  # 单总线需动态切换方向
trig_pin = gpio.GPIO("GPIOB2", gpio.Mode.OUT)
echo_pin = gpio.GPIO("GPIOB3", gpio.Mode.IN)
