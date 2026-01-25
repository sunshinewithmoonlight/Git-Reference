# ESP32-C6 WiFi 自动切换系统

自动检测并切换华为TC7001路由器中继到信号最强的WiFi。

## 功能特性

- ✅ 自动扫描并识别华为路由器中继器（通过固定BSSID）
- ✅ 智能重试连接机制（最多3次尝试，20秒超时）
- ✅ SCRAM-SHA256认证登录路由器（支持重试）
- ✅ RSA-OAEP加密WiFi密码（从零实现，适配MicroPython）
- ✅ 调用路由器扫描API获取所有可用WiFi及信号强度
- ✅ 自动选择信号最强的WiFi进行切换
- ✅ 72x40 OLED显示屏进度条显示（带100%位置高亮点）
- ✅ 完成后3分钟自动进入深度睡眠（超低功耗模式）
- ✅ 出错时显示中文错误信息，20秒后自动重启

## 硬件要求

- ESP32-C6 开发板
- SSD1306 OLED显示屏（72x40像素，I2C接口）
  - SCL: GPIO0
  - SDA: GPIO1
  - I2C地址: 0x3C
- RESET按钮（内置，用于重启设备）

## 软件要求

- MicroPython v1.24.0 或更高版本
- Python 3.x（用于PC端参考实现和字体生成）

## 文件说明

### ESP32端文件（需要上传到ESP32）

1. **wifi_auto_switch_v2.py** - 主程序
   - WiFi自动切换核心逻辑
   - 路由器API通信
   - OLED进度条显示（16x16中文字模）
   - 屏幕节能管理

2. **simple_rsa.py** - RSA加密模块
   - RSA-OAEP加密实现
   - MGF1掩码生成函数
   - 模幂运算

3. **ssd1306.py** - OLED驱动
   - SSD1306显示屏驱动
   - I2C通信

4. **main.py** - 启动脚本
   - ESP32启动时自动运行

5. **boot.py** - 引导配置
   - 基本系统配置

### PC端文件（参考实现和工具）

6. **wifi_huawei_TC7001_repeater_api.py** - PC版本
   - 完整的路由器API实现
   - 用于测试和参考

7. **generate_missing_fonts.py** - 字体生成工具
   - 从TrueType字体生成16x16中文字模
   - 自动生成Python字典格式

8. **fonts_16x16.txt** - 字体数据文件
   - 包含所有需要的中文字符的16x16字模数据

## 配置说明

### 1. 修改WiFi配置

编辑 `wifi_auto_switch_v2.py`，修改以下配置：

```python
# 已知WiFi配置
KNOWN_WIFI = {
    "CMCC-x4QR": "your_password",
    "TP000555": "your_password", 
    "柏柏": "your_password",
}

# 路由器配置
ROUTER_HOST = "192.168.10.1"  # 华为路由器地址
ROUTER_PASSWORD = "your_router_password"
REPEATER_BSSID = "f8:20:a9:9d:2a:24"  # 中继器的固定BSSID
```

### 2. WiFi中文名称映射（用于显示）

```python
WIFI_CHINESE_NAMES = {
    "CMCC-x4QR": "移动",
    "TP000555": "TP",
    "柏柏": "柏柏",
}
```

### 3. 屏幕和功耗配置

```python
SCREEN_TIMEOUT = 180  # 完成后3分钟进入深度睡眠
```

深度睡眠模式：
- 功耗降至最低（约10-150μA）
- 需要按RESET键重启设备
- 重启后重新执行WiFi切换流程

## 安装步骤

### 1. 安装MicroPython

```bash
# 下载MicroPython固件
# 烧录到ESP32-C6
esptool.py --chip esp32c6 --port /dev/ttyACM0 erase_flash
esptool.py --chip esp32c6 --port /dev/ttyACM0 write_flash -z 0x0 micropython.bin
```

### 2. 上传文件到ESP32

```bash
# 使用mpremote上传（注意：需要先删除旧文件）
sudo mpremote connect /dev/ttyACM0 fs rm :boot.py
sudo mpremote connect /dev/ttyACM0 fs cp boot.py :boot.py

sudo mpremote connect /dev/ttyACM0 fs rm :ssd1306.py
sudo mpremote connect /dev/ttyACM0 fs cp ssd1306.py :ssd1306.py

sudo mpremote connect /dev/ttyACM0 fs rm :simple_rsa.py
sudo mpremote connect /dev/ttyACM0 fs cp simple_rsa.py :simple_rsa.py

sudo mpremote connect /dev/ttyACM0 fs rm :wifi_auto_switch_v2.py
sudo mpremote connect /dev/ttyACM0 fs cp wifi_auto_switch_v2.py :wifi_auto_switch_v2.py

sudo mpremote connect /dev/ttyACM0 fs rm :main.py
sudo mpremote connect /dev/ttyACM0 fs cp main.py :main.py
```

### 3. 重启ESP32

```bash
sudo mpremote connect /dev/ttyACM0 reset
```

## 使用说明

### 自动运行

ESP32启动后会自动运行WiFi切换程序：

1. **启动** (5%) - 初始化系统
2. **扫描** (10%) - 扫描并识别中继器WiFi
3. **连接** (20%) - 连接到中继器（支持重试，进度递增）
4. **登录** (40-50%) - SCRAM-SHA256认证登录路由器
5. **扫描** (60-70%) - 路由器扫描所有可用WiFi
6. **切换** (80-90%) - 切换到信号最强的WiFi
7. **完成** (100%) - 显示对钩图标

### OLED显示

- **进度条** - 底部2像素高的进度条，从左向右增长
- **终点标记** - 最右端固定显示1x1像素高亮点（100%位置）
- **完成图标** - 居中显示圆圈+对钩图标
- **错误信息** - 出错时显示中文错误原因（连接超时、登录超时、扫描超时、切换超时、系统错误）

### 深度睡眠模式

- 完成后3分钟自动进入深度睡眠
- 关闭屏幕和大部分硬件
- 功耗降至最低（约10-150μA）
- 按RESET键重启设备并重新执行WiFi切换

### PC端测试

```bash
# 运行PC版本（用于测试路由器API）
python3 wifi_huawei_TC7001_repeater_api.py

# 手动选择WiFi
python3 wifi_huawei_TC7001_repeater_api.py --manual

# 指定目标WiFi
python3 wifi_huawei_TC7001_repeater_api.py --target "柏柏"
```

### 字体生成

如果需要添加新的中文字符：

```bash
# 编辑generate_missing_fonts.py，添加需要的字符
python3 generate_missing_fonts.py

# 将生成的字模数据复制到wifi_auto_switch_v2.py的CHINESE_FONTS_16x16字典中
```

## 技术细节

### SCRAM-SHA256认证

华为路由器使用非标准的HMAC参数顺序：

```python
# 标准顺序: HMAC(key, message)
# 华为顺序: HMAC(message, key)
client_key = hmac_sha256(b"Client Key", salted_password)  # 注意参数顺序
```

### RSA-OAEP加密

密码加密流程：

1. Base64编码密码
2. 分块（每块214字节）
3. RSA-OAEP加密每块
4. 连接所有加密块的十六进制表示

### 中继器识别

通过固定BSSID识别中继器：
- 中继器BSSID固定不变（f8:20:a9:9d:2a:24）
- 原始WiFi的BSSID是各自路由器的MAC地址
- 扫描时比较BSSID即可区分

### 连接优化

- **预连接机制** - 首次连接前先尝试3秒"唤醒"WiFi模块
- **扫描后延迟** - 扫描后等待10秒让WiFi模块稳定
- **智能重试** - 最多重试3次，每次20秒超时
- **不重置模块** - 重试时不重置WiFi模块，只断开重连

### 深度睡眠管理

- **自动进入** - 完成后3分钟自动进入深度睡眠
- **超低功耗** - 功耗约10-150μA，适合电池供电
- **无唤醒源** - 不配置唤醒源，需要按RESET键重启
- **完全关机** - 关闭屏幕和所有外设，只保留RTC

## 故障排除

### 连接失败

- 检查WiFi密码是否正确
- 检查REPEATER_BSSID是否正确
- 增加连接超时时间
- 查看串口输出的详细日志

### 登录失败

- 检查路由器密码是否正确
- 检查路由器地址（192.168.10.1）
- 确认路由器支持SCRAM-SHA256认证
- 查看重试日志

### 切换失败

- 检查路由器扫描是否返回目标WiFi
- 确认WiFi参数格式正确
- 查看errcode错误码
- 检查重试机制是否生效

### OLED显示异常

- 检查I2C连接（SCL=GPIO0, SDA=GPIO1）
- 确认I2C地址为0x3C
- 检查显示屏尺寸（72x40）
- 确认字模数据完整

### 屏幕不唤醒

- 设备已进入深度睡眠模式
- 按RESET键重启设备
- 检查屏幕I2C连接

### 深度睡眠问题

- 深度睡眠后无法通过BOOT键唤醒（设计如此）
- 需要按RESET键重启设备
- 重启后会重新执行完整的WiFi切换流程

## 开发日志

### 主要里程碑

1. ✅ 基础WiFi扫描和连接
2. ✅ SCRAM-SHA256认证实现
3. ✅ RSA-OAEP加密实现（从零开始）
4. ✅ 路由器API集成
5. ✅ 中文显示支持（12x12字模 → 16x16字模）
6. ✅ 连接重试机制（预连接优化）
7. ✅ 完整错误处理
8. ✅ 进度条显示（替代文字显示）
9. ✅ 深度睡眠模式（超低功耗）
10. ✅ 错误时中文提示和自动重启

### 已知问题

- 路由器扫描较慢（约20秒，路由器限制）
- 深度睡眠后需要按RESET键重启（设计如此）

## 许可证

MIT License

## 作者

开发于2026年1月

## 参考资料

- [MicroPython文档](https://docs.micropython.org/)
- [ESP32-C6技术手册](https://www.espressif.com/sites/default/files/documentation/esp32-c6_technical_reference_manual_en.pdf)
- [SSD1306数据手册](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf)
- [SCRAM-SHA256规范](https://tools.ietf.org/html/rfc7677)
- [RSA-OAEP规范](https://tools.ietf.org/html/rfc8017)
