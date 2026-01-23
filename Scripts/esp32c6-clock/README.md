# ESP32-C6 网络时钟

这是一个运行在ESP32-C6上的网络时钟程序，使用OLED显示屏显示圆形时钟界面。

## 硬件配置

- **开发板**: ESP32-C6
- **显示屏**: SSD1306 OLED (72x40像素, I2C接口)
- **I2C引脚**:
  - SCL: GPIO0
  - SDA: GPIO1
- **按键**: BOOT按键 (GPIO9)

## 功能特性

1. **自动连接WiFi**: 启动时自动连接到配置的WiFi网络
2. **网络时间同步**: 通过NTP服务器同步时间（使用阿里云NTP服务器）
3. **圆形时钟显示**: 
   - 左侧显示圆形时钟表盘（带时针、分针、秒针）
   - 右侧显示数字时间（12小时制）和日期
4. **屏幕旋转**: 按BOOT键可翻转显示方向（0°/180°），配置会保存到文件
5. **启动进度条**: 显示WiFi连接和时间同步的进度

## 文件说明

- `boot.py`: 启动文件（默认为空）
- `main.py`: 主程序，包含时钟逻辑
- `ssd1306.py`: SSD1306 OLED驱动库
- `clock_config.txt`: 保存显示方向配置（0或1）

## WiFi配置

在 `main.py` 中修改以下配置：

```python
WIFI_SSID = "你的WiFi名称"
WIFI_PASSWORD = "你的WiFi密码"
```

## 使用方法

1. 将所有文件上传到ESP32-C6
2. 重启设备，程序会自动运行
3. 启动过程中会显示进度条
4. 连接成功后显示时钟界面
5. 按BOOT键可翻转显示方向

## 时区设置

默认时区为UTC+8（中国时间），可在 `main.py` 中修改：

```python
TIMEZONE_OFFSET = 8 * 3600  # 修改为你的时区偏移（秒）
```

## 上传文件到ESP32-C6

使用 mpremote 工具：

```bash
# 上传单个文件
sudo mpremote connect /dev/ttyACM0 cp boot.py :boot.py
sudo mpremote connect /dev/ttyACM0 cp main.py :main.py
sudo mpremote connect /dev/ttyACM0 cp ssd1306.py :ssd1306.py

# 或批量上传
sudo mpremote connect /dev/ttyACM0 cp boot.py main.py ssd1306.py :

# 重启设备
sudo mpremote connect /dev/ttyACM0 soft-reset
```

## 提取文件

从ESP32-C6提取文件到本地：

```bash
# 列出设备上的文件
sudo mpremote connect /dev/ttyACM0 ls

# 读取文件内容
sudo mpremote connect /dev/ttyACM0 cat main.py

# 复制文件到本地
sudo mpremote connect /dev/ttyACM0 cp :main.py main.py
```
