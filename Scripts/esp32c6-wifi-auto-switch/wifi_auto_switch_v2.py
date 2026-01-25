"""
ESP32-C6 WiFi自动切换 V2
策略：连接到已知WiFi（可能是中继器），然后切换到最强信号
"""

from machine import Pin, SoftI2C
import ssd1306
import network
import time
import urequests
import json
import ubinascii

# 屏幕控制全局变量
screen_on = True
screen_off_time = 0  # 屏幕关闭的时间戳
SCREEN_TIMEOUT = 180  # 完成后3分钟关闭屏幕并进入深度睡眠

# 已知WiFi配置
KNOWN_WIFI = {
    "CMCC-x4QR": "bdmc62781899",
    "TP000555": "19860311", 
    # "HL5G": "88888888qq",  # 效果不好，暂时禁用
    "柏柏": "bb888888",
}

# WiFi中文名称映射（用于OLED显示）
WIFI_CHINESE_NAMES = {
    "CMCC-x4QR": "移动",
    "TP000555": "TP",
    "柏柏": "柏柏",
}

# 中文字模（16x16像素，从TrueType字体生成）
CHINESE_FONTS_16x16 = {
    '移': [
        0x00,0x00, 0x00,0x00,
        0x04,0x20, 0x78,0x7C,
        0x50,0xFC, 0x13,0x8C,
        0x7E,0x58, 0x10,0x70,
        0x1B,0xC0, 0x36,0x3E,
        0x34,0xFE, 0x71,0xC4,
        0xD3,0x6C, 0x10,0x18,
        0x10,0x60, 0x13,0x80,
    ],
    '动': [
        0x00,0x00, 0x00,0x00,
        0x00,0x20, 0x7E,0x20,
        0x00,0x20, 0x00,0xFE,
        0x00,0x22, 0x7E,0x22,
        0x10,0x22, 0x10,0x22,
        0x36,0x62, 0x22,0x46,
        0x62,0x46, 0x7D,0xC6,
        0x00,0x84, 0x01,0x1C,
    ],
    '柏': [
        0x00,0x00, 0x00,0x00,
        0x10,0x20, 0x10,0x20,
        0x11,0xFE, 0x7D,0x06,
        0x11,0x06, 0x19,0x06,
        0x39,0x06, 0x35,0xFE,
        0x35,0x06, 0x51,0x06,
        0x51,0x06, 0x11,0x06,
        0x11,0xFE, 0x11,0x06,
    ],
    '连': [
        0x00,0x00, 0x00,0x00,
        0x00,0xC0, 0x60,0x80,
        0x37,0xFC, 0x01,0x80,
        0x01,0x20, 0x02,0x20,
        0x73,0xFC, 0x10,0x20,
        0x10,0x20, 0x17,0xFE,
        0x10,0x20, 0x10,0x20,
        0x3C,0x00, 0x47,0xFE,
    ],
    '接': [
        0x00,0x00, 0x00,0x00,
        0x10,0x20, 0x10,0x20,
        0x13,0xFE, 0x7C,0x8C,
        0x10,0x88, 0x13,0xFE,
        0x10,0x00, 0x1C,0x40,
        0x73,0xFE, 0x50,0x88,
        0x11,0x08, 0x10,0xF8,
        0x10,0x38, 0x71,0xC6,
    ],
    '扫': [
        0x00,0x00, 0x00,0x00,
        0x10,0x00, 0x10,0x00,
        0x11,0xFE, 0x7C,0x06,
        0x10,0x06, 0x10,0x06,
        0x11,0xFE, 0x1D,0xFE,
        0x70,0x06, 0x50,0x06,
        0x10,0x06, 0x10,0x06,
        0x13,0xFE, 0x70,0x06,
    ],
    '描': [
        0x00,0x00, 0x00,0x00,
        0x10,0x88, 0x10,0x88,
        0x13,0xFE, 0x78,0x88,
        0x10,0x88, 0x10,0x00,
        0x17,0xFE, 0x1F,0x26,
        0x73,0x26, 0x13,0xFE,
        0x13,0x26, 0x13,0x26,
        0x13,0xFE, 0x73,0xFE,
    ],
    '登': [
        0x00,0x00, 0x00,0x00,
        0x3F,0xC8, 0x3F,0x70,
        0x26,0x66, 0x3C,0x38,
        0x3F,0xFC, 0x60,0x06,
        0x1F,0xF8, 0x1F,0xF8,
        0x10,0x18, 0x1F,0xF8,
        0x00,0x00, 0x08,0x30,
        0x04,0x20, 0x7F,0xFE,
    ],
    '录': [
        0x00,0x00, 0x00,0x00,
        0x1F,0xF0, 0x1F,0xF0,
        0x00,0x10, 0x1F,0xF0,
        0x00,0x10, 0x00,0x10,
        0x7F,0xFE, 0x01,0x80,
        0x19,0xCC, 0x09,0xF8,
        0x07,0xB0, 0x1D,0x98,
        0x71,0x8E, 0x07,0x00,
    ],
    '切': [
        0x00,0x00, 0x00,0x00,
        0x10,0x00, 0x10,0xFE,
        0x10,0x66, 0x12,0x66,
        0x3C,0x66, 0x70,0x66,
        0x10,0x66, 0x10,0x46,
        0x10,0x46, 0x10,0x44,
        0x12,0x44, 0x1C,0xC4,
        0x10,0x84, 0x01,0x1C,
    ],
    '换': [
        0x00,0x00, 0x00,0x00,
        0x10,0xC0, 0x10,0xF8,
        0x11,0xF8, 0x7B,0x10,
        0x13,0xFC, 0x13,0xFC,
        0x17,0x24, 0x1F,0x24,
        0x73,0x64, 0x13,0xFE,
        0x10,0x50, 0x10,0xD8,
        0x11,0x8C, 0x77,0x06,
    ],
    '成': [
        0x00,0x00, 0x00,0x00,
        0x00,0x58, 0x00,0x48,
        0x3F,0xFC, 0x3F,0xFC,
        0x20,0x40, 0x20,0x44,
        0x3E,0x4C, 0x22,0x68,
        0x22,0x28, 0x22,0x38,
        0x22,0x30, 0x62,0x30,
        0x4E,0x7A, 0x40,0xCE,
    ],
    '功': [
        0x00,0x00, 0x00,0x00,
        0x00,0x60, 0x7E,0x60,
        0x7E,0x60, 0x11,0xFE,
        0x10,0x62, 0x10,0x62,
        0x10,0x42, 0x10,0x46,
        0x10,0x46, 0x10,0xC6,
        0x1E,0x86, 0x79,0x86,
        0x01,0x04, 0x06,0x3C,
    ],
    '失': [
        0x00,0x00, 0x00,0x00,
        0x00,0x80, 0x08,0x80,
        0x18,0x80, 0x1F,0xFC,
        0x30,0x80, 0x20,0x80,
        0x20,0x80, 0x7F,0xFE,
        0x01,0x80, 0x03,0xC0,
        0x06,0x60, 0x0C,0x30,
        0x18,0x1C, 0x70,0x06,
    ],
    '败': [
        0x00,0x00, 0x00,0x00,
        0x00,0x20, 0x3E,0x20,
        0x22,0x60, 0x2A,0x7E,
        0x2A,0x44, 0x2A,0x44,
        0x2A,0xC4, 0x2A,0xEC,
        0x2A,0x28, 0x2A,0x38,
        0x3A,0x10, 0x14,0x38,
        0x32,0x6C, 0x62,0xC6,
    ],
    '错': [
        0x00,0x00, 0x00,0x00,
        0x10,0x48, 0x30,0x48,
        0x3E,0xFE, 0x60,0x48,
        0x40,0x48, 0x3D,0xFE,
        0x08,0x00, 0x08,0xFE,
        0x7E,0x86, 0x08,0x86,
        0x08,0xFE, 0x08,0x86,
        0x0E,0xFE, 0x08,0x86,
    ],
    '误': [
        0x00,0x00, 0x00,0x00,
        0x20,0x00, 0x13,0xFC,
        0x1B,0x04, 0x03,0x04,
        0x03,0xFC, 0x70,0x00,
        0x13,0xFC, 0x10,0x60,
        0x10,0x40, 0x17,0xFE,
        0x10,0xE0, 0x18,0xB0,
        0x19,0x98, 0x06,0x06,
    ],
    '无': [
        0x00,0x00, 0x00,0x00,
        0x3F,0xFC, 0x01,0x00,
        0x01,0x00, 0x01,0x00,
        0x7F,0xFE, 0x7F,0xFE,
        0x03,0xC0, 0x02,0xC0,
        0x06,0xC0, 0x0C,0xC0,
        0x08,0xC2, 0x30,0xC2,
        0x60,0xFE, 0x00,0x00,
    ],
    '重': [
        0x00,0x00, 0x00,0x00,
        0x00,0x3C, 0x3F,0xE0,
        0x01,0x80, 0x7F,0xFE,
        0x01,0x80, 0x3F,0xFC,
        0x21,0x84, 0x3F,0xFC,
        0x21,0x84, 0x3F,0xFC,
        0x01,0x80, 0x7F,0xFC,
        0x01,0x80, 0x7F,0xFE,
    ],
    '试': [
        0x00,0x00, 0x00,0x00,
        0x20,0x14, 0x10,0x14,
        0x18,0x10, 0x03,0xFE,
        0x00,0x10, 0x70,0x10,
        0x13,0xD0, 0x10,0x90,
        0x10,0x90, 0x10,0x90,
        0x10,0x98, 0x18,0xEA,
        0x1B,0xCA, 0x00,0x0E,
    ],
    '启': [
        0x00,0x00, 0x00,0x00,
        0x01,0x80, 0x00,0x80,
        0x1F,0xFC, 0x10,0x04,
        0x10,0x04, 0x1F,0xFC,
        0x1F,0xFC, 0x10,0x00,
        0x17,0xFC, 0x17,0xFC,
        0x34,0x04, 0x34,0x04,
        0x67,0xFC, 0x44,0x04,
    ],
    '等': [
        0x00,0x00, 0x18,0x20,
        0x3F,0x7E, 0x64,0xD8,
        0x40,0x00, 0x01,0x80,
        0x3F,0xFC, 0x01,0x80,
        0x7F,0xFE, 0x00,0x10,
        0x3F,0xFE, 0x00,0x10,
        0x18,0x10, 0x0C,0x10,
        0x01,0xF0, 0x00,0x00,
    ],
    '待': [
        0x00,0x00, 0x00,0x00,
        0x08,0x20, 0x18,0x20,
        0x31,0xFE, 0x60,0x20,
        0x0C,0x20, 0x1B,0xFE,
        0x10,0x08, 0x30,0x08,
        0x53,0xFE, 0x10,0x08,
        0x11,0x88, 0x10,0x88,
        0x10,0x08, 0x10,0x38,
    ],
    '获': [
        0x00,0x00, 0x00,0x00,
        0x04,0x20, 0x7F,0xFE,
        0x7F,0xFE, 0x04,0x20,
        0x26,0x20, 0x3C,0x2C,
        0x38,0x20, 0x69,0xFE,
        0x0C,0x20, 0x1C,0x70,
        0x74,0x50, 0x04,0xD8,
        0x0C,0x8C, 0x3B,0x06,
    ],
    '取': [
        0x00,0x00, 0x00,0x00,
        0x7F,0xFE, 0x22,0x46,
        0x22,0x44, 0x3E,0x64,
        0x22,0x24, 0x22,0x2C,
        0x3E,0x28, 0x22,0x38,
        0x22,0x18, 0x2F,0x18,
        0x7E,0x2C, 0x02,0x64,
        0x02,0xC2, 0x00,0x00,
    ],
    '解': [
        0x00,0x00, 0x00,0x00,
        0x18,0x00, 0x1E,0xFE,
        0x32,0x22, 0x64,0x22,
        0x7F,0x5E, 0x29,0x00,
        0x29,0x78, 0x3F,0x7E,
        0x29,0x7E, 0x3F,0x18,
        0x29,0xFE, 0x29,0x18,
        0x29,0x18, 0x67,0x18,
    ],
    '析': [
        0x00,0x00, 0x00,0x00,
        0x18,0x02, 0x18,0xFE,
        0x18,0x80, 0x7E,0x80,
        0x18,0x80, 0x18,0xFE,
        0x3C,0x88, 0x3F,0x88,
        0x39,0x88, 0x59,0x88,
        0x59,0x08, 0x19,0x08,
        0x19,0x08, 0x1B,0x08,
    ],
    '公': [
        0x00,0x00, 0x00,0x00,
        0x04,0x20, 0x0C,0x30,
        0x08,0x10, 0x18,0x08,
        0x11,0x0C, 0x31,0x06,
        0x63,0x02, 0x02,0x20,
        0x06,0x20, 0x0C,0x10,
        0x08,0x18, 0x13,0xF8,
        0x1F,0x8C, 0x00,0x00,
    ],
    '钥': [
        0x00,0x00, 0x00,0x00,
        0x10,0x7E, 0x30,0x7E,
        0x3E,0x46, 0x60,0x46,
        0x40,0x7E, 0x3C,0x46,
        0x08,0x46, 0x08,0x46,
        0x7E,0xFE, 0x08,0xC6,
        0x08,0x86, 0x08,0x86,
        0x0E,0x86, 0x09,0x9C,
    ],
    '加': [
        0x00,0x00, 0x00,0x00,
        0x10,0x00, 0x10,0x7E,
        0x10,0x7E, 0x7F,0x46,
        0x11,0x46, 0x11,0x46,
        0x11,0x46, 0x11,0x46,
        0x11,0x46, 0x13,0x46,
        0x33,0x46, 0x23,0x7E,
        0x62,0x7E, 0x4E,0x46,
    ],
    '密': [
        0x00,0x00, 0x01,0x00,
        0x7F,0xFE, 0x7F,0xFE,
        0x43,0x92, 0x04,0xB0,
        0x34,0xEC, 0x67,0x96,
        0x1E,0x12, 0x77,0xF0,
        0x01,0x80, 0x21,0x84,
        0x21,0x84, 0x3F,0xFC,
        0x3F,0xFC, 0x00,0x00,
    ],
    '发': [
        0x00,0x00, 0x00,0x00,
        0x01,0x00, 0x11,0x10,
        0x33,0x08, 0x22,0x00,
        0x3F,0xFC, 0x02,0x00,
        0x06,0x00, 0x07,0xFC,
        0x0E,0x08, 0x1B,0x10,
        0x31,0xB0, 0x60,0xE0,
        0x43,0xB8, 0x0E,0x0E,
    ],
    '送': [
        0x00,0x00, 0x01,0x08,
        0x61,0x98, 0x30,0x10,
        0x03,0xFC, 0x00,0x60,
        0x00,0x60, 0x77,0xFE,
        0x10,0x40, 0x10,0x70,
        0x10,0xD8, 0x13,0x8C,
        0x12,0x04, 0x3C,0x00,
        0x47,0xFE, 0x00,0x00,
    ],
    '验': [
        0x00,0x00, 0x00,0x00,
        0x00,0x20, 0x7C,0x20,
        0x04,0x50, 0x24,0xD8,
        0x25,0x8C, 0x2F,0xFE,
        0x2C,0x00, 0x7E,0x24,
        0x07,0x24, 0x04,0xAC,
        0x34,0xA8, 0x64,0x88,
        0x04,0x18, 0x1D,0xFE,
    ],
    '证': [
        0x00,0x00, 0x00,0x00,
        0x20,0x00, 0x33,0xFE,
        0x10,0x20, 0x00,0x20,
        0x00,0x20, 0x71,0x20,
        0x11,0x20, 0x11,0x3C,
        0x11,0x20, 0x11,0x20,
        0x11,0x20, 0x19,0x20,
        0x19,0x20, 0x17,0xFE,
    ],
    '计': [
        0x00,0x00, 0x00,0x00,
        0x30,0x20, 0x10,0x20,
        0x18,0x20, 0x00,0x20,
        0x00,0x20, 0x77,0xFE,
        0x10,0x20, 0x10,0x20,
        0x10,0x20, 0x10,0x20,
        0x14,0x20, 0x14,0x20,
        0x18,0x20, 0x00,0x20,
    ],
    '算': [
        0x00,0x00, 0x18,0x20,
        0x3F,0x7E, 0x64,0xD8,
        0x40,0x00, 0x1F,0xFC,
        0x10,0x0C, 0x1F,0xFC,
        0x1F,0xFC, 0x10,0x0C,
        0x1F,0xFC, 0x04,0x20,
        0x7F,0xFE, 0x0C,0x20,
        0x38,0x20, 0x00,0x00,
    ],
    '认': [
        0x00,0x00, 0x00,0x00,
        0x30,0x20, 0x10,0x20,
        0x18,0x20, 0x00,0x20,
        0x00,0x60, 0x70,0x60,
        0x10,0x60, 0x10,0x60,
        0x10,0x50, 0x10,0x50,
        0x14,0xD8, 0x15,0x88,
        0x1B,0x04, 0x06,0x06,
    ],
    '超': [
        0x00,0x00, 0x00,0x00,
        0x08,0x20, 0x18,0x20,
        0x31,0xFE, 0x60,0x20,
        0x0C,0x20, 0x1B,0xFE,
        0x10,0x08, 0x30,0x08,
        0x53,0xFE, 0x10,0x08,
        0x11,0x88, 0x10,0x88,
        0x10,0x08, 0x10,0x38,
    ],
    '时': [
        0x00,0x00, 0x00,0x00,
        0x08,0x00, 0x08,0xFE,
        0x08,0x02, 0x7F,0x02,
        0x08,0x02, 0x08,0xFE,
        0x08,0x02, 0x0F,0xF2,
        0x78,0x02, 0x08,0x02,
        0x08,0x02, 0x08,0x02,
        0x08,0x0E, 0x08,0x00,
    ],
}

def draw_chinese_16x16(x, y, char):
    """绘制16x16中文字符"""
    if char not in CHINESE_FONTS_16x16:
        # 如果没有字模，显示方框
        oled.rect(x, y, 16, 16, 1)
        return 17
    
    font_data = CHINESE_FONTS_16x16[char]
    # 16x16字模，每行2个字节（16位）
    for row in range(16):
        byte_high = font_data[row * 2]
        byte_low = font_data[row * 2 + 1]
        bits = (byte_high << 8) | byte_low
        
        for col in range(16):
            if bits & (0x8000 >> col):
                px = x + col
                py = y + row
                if 0 <= px < 72 and 0 <= py < 40:
                    oled.pixel(px, py, 1)
    return 17  # 返回17像素宽度（包含1像素间距）

def draw_text_mixed(x, y, text):
    """绘制混合文本（中英文）- 单行显示"""
    offset = 0
    for char in text:
        if char in CHINESE_FONTS_16x16:
            # 中文字符 16x16
            width = draw_chinese_16x16(x + offset, y, char)
            offset += width
        else:
            # 英文/数字 8x8
            oled.text(char, x + offset, y)
            offset += 6  # 英文字符宽度
    return offset

def get_display_name(ssid):
    """获取WiFi的显示名称"""
    return WIFI_CHINESE_NAMES.get(ssid, ssid[:6])

# 路由器配置
ROUTER_HOST = "192.168.10.1"  # 华为路由器固定地址
ROUTER_PASSWORD = "@congzheng"
REPEATER_BSSID = "f8:20:a9:9d:2a:24"  # 华为路由器中继器的固定BSSID

# 初始化OLED
i2c = SoftI2C(scl=Pin(0), sda=Pin(1), freq=100000)
oled = ssd1306.SSD1306_I2C(72, 40, i2c, addr=0x3C)

class SimpleRouter:
    def __init__(self, host=ROUTER_HOST):
        self.base_url = f"http://{host}"
        self.csrf_param = None
        self.csrf_token = None
        self.cookies = {}  # 添加cookie存储
        self.enc_pubkey_n = None  # RSA公钥N
        self.enc_pubkey_e = None  # RSA公钥E
        print(f"路由器地址: {host}")
    
    def _extract_csrf(self, text):
        lines = text.split('\n')
        for line in lines:
            if 'name="csrf_param"' in line and 'content=' in line:
                start = line.find('content="') + 9
                end = line.find('"', start)
                if start > 8 and end > start:
                    self.csrf_param = line[start:end]
            if 'name="csrf_token"' in line and 'content=' in line:
                start = line.find('content="') + 9
                end = line.find('"', start)
                if start > 8 and end > start:
                    self.csrf_token = line[start:end]
        return bool(self.csrf_param and self.csrf_token)
    
    def _hmac_sha256(self, key, msg):
        """简化的HMAC-SHA256实现"""
        import uhashlib
        
        # 如果key太长，先hash
        if len(key) > 64:
            key = uhashlib.sha256(key).digest()
        
        # 填充key到64字节
        if len(key) < 64:
            key = key + b'\x00' * (64 - len(key))
        
        # HMAC算法
        o_key_pad = bytes(x ^ 0x5c for x in key)
        i_key_pad = bytes(x ^ 0x36 for x in key)
        
        inner = uhashlib.sha256(i_key_pad + msg).digest()
        return uhashlib.sha256(o_key_pad + inner).digest()
    
    def _pbkdf2_sha256(self, password, salt, iterations):
        """简化的PBKDF2-SHA256实现"""
        import uhashlib
        
        # PBKDF2算法的简化实现
        password_bytes = password.encode('utf-8') if isinstance(password, str) else password
        
        # 第一次迭代
        u = self._hmac_sha256(password_bytes, salt + b'\x00\x00\x00\x01')
        result = u
        
        # 后续迭代
        for i in range(iterations - 1):
            u = self._hmac_sha256(password_bytes, u)
            result = bytes(x ^ y for x, y in zip(result, u))
        
        return result
    
    def _generate_nonce(self):
        """生成随机nonce"""
        import os
        import binascii
        return binascii.hexlify(os.urandom(32)).decode('utf-8')
    
    def _bit_length(self, n):
        """计算整数的位长度"""
        if n == 0:
            return 0
        return len(bin(n)) - 2
    
    def _i2osp(self, x, x_len):
        """整数转字节串（大端序）"""
        return x.to_bytes(x_len, 'big')
    
    def _os2ip(self, x):
        """字节串转整数（大端序）"""
        return int.from_bytes(x, 'big')
    
    def _mgf1(self, seed, length):
        """MGF1掩码生成函数（使用SHA1）"""
        import uhashlib
        hlen = 20
        output = b''
        counter = 0
        while len(output) < length:
            c = self._i2osp(counter, 4)
            output += uhashlib.sha1(seed + c).digest()
            counter += 1
        return output[:length]
    
    def _rsa_oaep_encrypt(self, message, n, e):
        """RSA-OAEP加密"""
        import uhashlib
        import os
        
        k = (self._bit_length(n) + 7) // 8
        hlen = 20
        
        m_len = len(message)
        if m_len > k - 2 * hlen - 2:
            raise ValueError("Message too long")
        
        lhash = uhashlib.sha1(b'').digest()
        ps_len = k - m_len - 2 * hlen - 2
        ps = b'\x00' * ps_len
        db = lhash + ps + b'\x01' + message
        seed = os.urandom(hlen)
        db_mask = self._mgf1(seed, k - hlen - 1)
        masked_db = bytes(x ^ y for x, y in zip(db, db_mask))
        seed_mask = self._mgf1(masked_db, hlen)
        masked_seed = bytes(x ^ y for x, y in zip(seed, seed_mask))
        em = b'\x00' + masked_seed + masked_db
        m = self._os2ip(em)
        c = pow(m, e, n)
        return self._i2osp(c, k)
    
    def _encrypt_password(self, password):
        """按照PC版本的方式加密密码"""
        import ubinascii
        
        if not self.enc_pubkey_n or not self.enc_pubkey_e:
            raise ValueError("Public key not available")
        
        n = int(self.enc_pubkey_n, 16)
        e = int(self.enc_pubkey_e, 16)
        
        # base64编码
        b64_input = ubinascii.b2a_base64(password.encode('utf-8')).decode('utf-8').strip()
        
        # 分块加密
        chunk_size = 214
        result = ''
        
        for i in range(0, len(b64_input), chunk_size):
            chunk = b64_input[i:i+chunk_size]
            encrypted = self._rsa_oaep_encrypt(chunk.encode('utf-8'), n, e)
            result += ubinascii.hexlify(encrypted).decode()
        
        return result
    
    def get_enc_pubkey(self):
        """获取RSA公钥"""
        import socket
        
        host = self.base_url.replace('http://', '').split('/')[0]
        
        headers = f"GET /api/system/encpubkey HTTP/1.1\r\n"
        headers += f"Host: {host}\r\n"
        headers += f"Accept: application/json\r\n"
        headers += f"X-Requested-With: XMLHttpRequest\r\n"
        headers += f"_ResponseFormat: JSON\r\n"
        headers += f"Referer: {self.base_url}/html/index.html\r\n"
        
        cookie_str = '; '.join([f"{k}={v}" for k, v in self.cookies.items()])
        if cookie_str:
            headers += f"Cookie: {cookie_str}\r\n"
        headers += f"{self.csrf_param}: {self.csrf_token}\r\n"
        headers += "Connection: close\r\n\r\n"
        
        try:
            s = socket.socket()
            s.settimeout(20)  # 超时20秒
            addr = socket.getaddrinfo(host, 80)[0][-1]
            s.connect(addr)
            s.send(headers.encode())
            
            data = b""
            while True:
                try:
                    chunk = s.recv(512)
                    if not chunk:
                        break
                    data += chunk
                    if len(data) > 2048:
                        break
                except:
                    break
            
            s.close()
            
            text = data.decode('utf-8', 'ignore')
            pubkey = self._parse_json(text)
            
            if pubkey:
                self.enc_pubkey_n = pubkey.get('EncpubkeyN')
                self.enc_pubkey_e = pubkey.get('EncpubkeyE')
                return True
        except:
            pass
        
        return False
    
    def login_full(self):
        """完整的SCRAM-SHA256登录（包含获取CSRF）- 支持重试"""
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                import uhashlib
                import binascii
                
                if attempt > 0:
                    print(f"\n登录重试 {attempt + 1}/{max_retries}...")
                    show_msg("", "", "", 40 + attempt * 2)
                    time.sleep(2)
                
                # 先获取CSRF
                show_msg("", "", "", 41)
                print("获取CSRF...")
                if not self.login_simple():
                    if attempt < max_retries - 1:
                        continue
                    return False
                
                show_msg("", "", "", 43)
                print("开始SCRAM认证...")
                
                # 步骤1: 获取nonce
                first_nonce = self._generate_nonce()
                
                payload1 = {
                    'csrf': {'csrf_param': self.csrf_param, 'csrf_token': self.csrf_token},
                    'data': {'username': 'admin', 'firstnonce': first_nonce}
                }
                
                body1 = self._json_dumps(payload1)
                resp1_text = self._http_post('/api/system/user_login_nonce', body1)
                
                # 解析响应
                nonce_resp = self._parse_json(resp1_text)
                
                # 先更新CSRF（即使出错也要更新）
                if nonce_resp and nonce_resp.get('csrf_param'):
                    self.csrf_param = nonce_resp['csrf_param']
                    self.csrf_token = nonce_resp['csrf_token']
                
                # 检查err（不是errcode）
                if not nonce_resp or nonce_resp.get('err', -1) != 0:
                    print(f"获取nonce失败, err={nonce_resp.get('err') if nonce_resp else 'None'}")
                    if attempt < max_retries - 1:
                        continue
                    return False
                
                salt = nonce_resp.get('salt', '')
                iterations = nonce_resp.get('iterations', 100)
                server_nonce = nonce_resp.get('servernonce', '')
                
                # 更新CSRF
                self.csrf_param = nonce_resp.get('csrf_param', self.csrf_param)
                self.csrf_token = nonce_resp.get('csrf_token', self.csrf_token)
                
                # 步骤2: 计算proof
                show_msg("", "", "", 46)
                auth_msg = f"{first_nonce},{server_nonce},{server_nonce}"
                
                # PBKDF2
                salt_bytes = binascii.unhexlify(salt)
                salted_password = self._pbkdf2_sha256(ROUTER_PASSWORD, salt_bytes, iterations)
                
                # HMAC计算（使用PC版本的参数顺序）
                client_key = self._hmac_sha256(b"Client Key", salted_password)
                stored_key = uhashlib.sha256(client_key).digest()
                client_signature = self._hmac_sha256(auth_msg.encode('utf-8'), stored_key)
                client_proof = bytes(x ^ y for x, y in zip(client_key, client_signature))
                
                # 发送proof
                show_msg("", "", "", 49)
                payload2 = {
                    'csrf': {'csrf_param': self.csrf_param, 'csrf_token': self.csrf_token},
                    'data': {
                        'clientproof': binascii.hexlify(client_proof).decode(),
                        'finalnonce': server_nonce
                    }
                }
                
                body2 = self._json_dumps(payload2)
                resp2_text = self._http_post('/api/system/user_login_proof', body2)
                
                # 解析响应
                proof_resp = self._parse_json(resp2_text)
                if not proof_resp:
                    print("登录失败：无响应")
                    if attempt < max_retries - 1:
                        continue
                    return False
                
                # 更新CSRF
                self.csrf_param = proof_resp.get('csrf_param', self.csrf_param)
                self.csrf_token = proof_resp.get('csrf_token', self.csrf_token)
                
                success = proof_resp.get('err') == 0
                if success:
                    print("✓ 登录成功")
                    return True
                else:
                    print(f"✗ 登录失败: err={proof_resp.get('err')}")
                    if attempt < max_retries - 1:
                        continue
                    return False
                
            except Exception as e:
                print(f"登录错误: {e}")
                if attempt < max_retries - 1:
                    print(f"将在2秒后重试...")
                    time.sleep(2)
                    continue
                else:
                    import sys
                    sys.print_exception(e)
                    return False
        
        return False
    
    def _json_dumps(self, obj):
        """简单的JSON序列化"""
        import json
        return json.dumps(obj, separators=(',', ':'))
    
    def _parse_json(self, text):
        """从HTTP响应中解析JSON"""
        # 跳过HTTP headers
        if '\r\n\r\n' in text:
            text = text.split('\r\n\r\n', 1)[1]
        
        try:
            import json
            return json.loads(text)
        except:
            return None
    
    def _http_post(self, path, body, content_type='application/json;charset=UTF-8'):
        """发送HTTP POST请求"""
        import socket
        
        host = self.base_url.replace('http://', '').split('/')[0]
        body_bytes = body.encode('utf-8')
        
        # 构造Cookie header
        cookie_str = '; '.join([f"{k}={v}" for k, v in self.cookies.items()])
        
        headers = f"POST {path} HTTP/1.1\r\n"
        headers += f"Host: {host}\r\n"
        headers += f"Accept: application/json, text/javascript, */*; q=0.01\r\n"
        headers += f"Content-Type: {content_type}\r\n"
        headers += f"Content-Length: {len(body_bytes)}\r\n"
        headers += f"X-Requested-With: XMLHttpRequest\r\n"
        headers += f"_ResponseFormat: JSON\r\n"
        headers += f"Referer: {self.base_url}/html/index.html\r\n"
        if cookie_str:
            headers += f"Cookie: {cookie_str}\r\n"
        headers += f"{self.csrf_param}: {self.csrf_token}\r\n"
        headers += "Connection: close\r\n\r\n"
        
        s = socket.socket()
        s.settimeout(15)  # 超时15秒
        
        try:
            addr = socket.getaddrinfo(host, 80)[0][-1]
            s.connect(addr)
            
            s.send(headers.encode())
            s.send(body_bytes)
            
            # 接收响应
            data = b""
            headers_done = False
            response_headers = ""
            
            while True:
                try:
                    chunk = s.recv(512)
                    if not chunk:
                        break
                    data += chunk
                    
                    # 提取响应headers（用于更新cookies）
                    if not headers_done and b'\r\n\r\n' in data:
                        headers_end = data.find(b'\r\n\r\n')
                        response_headers = data[:headers_end].decode('utf-8', 'ignore')
                        headers_done = True
                        
                        # 更新cookies
                        for line in response_headers.split('\r\n'):
                            if line.lower().startswith('set-cookie:'):
                                cookie_str = line.split(':', 1)[1].strip()
                                cookie_parts = cookie_str.split(';')[0].split('=', 1)
                                if len(cookie_parts) == 2:
                                    self.cookies[cookie_parts[0]] = cookie_parts[1]
                    
                    if len(data) > 4096:
                        break
                except:
                    break
            
            s.close()
            
            return data.decode('utf-8', 'ignore')
        except Exception as e:
            try:
                s.close()
            except:
                pass
            return ""
    
    def login_simple(self):
        """简化登录（仅获取CSRF）- 使用socket直接读取"""
        try:
            show_msg("", "", "", 41)
            print("连接路由器...")
            import socket
            
            # 解析host
            host = self.base_url.replace('http://', '').split('/')[0]
            
            # 创建socket
            s = socket.socket()
            s.settimeout(20)  # 超时20秒
            
            # 连接
            addr = socket.getaddrinfo(host, 80)[0][-1]
            s.connect(addr)
            
            # 发送HTTP请求
            request = b"GET /html/index.html HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n" % host.encode()
            s.send(request)
            
            show_msg("", "", "", 42)
            print("接收数据...")
            # 接收响应
            data = b""
            headers_done = False
            headers_text = ""
            
            while True:
                try:
                    chunk = s.recv(1024)
                    if not chunk:
                        break
                    data += chunk
                    
                    # 提取headers（用于获取cookies）
                    if not headers_done and b'\r\n\r\n' in data:
                        headers_end = data.find(b'\r\n\r\n')
                        headers_text = data[:headers_end].decode('utf-8', 'ignore')
                        headers_done = True
                    
                    if len(data) > 51200:  # 最多50KB
                        break
                except:
                    break
            
            s.close()
            
            print(f"收到 {len(data)} 字节")
            
            if len(data) < 100:
                print("响应太短")
                return False
            
            # 提取cookies
            for line in headers_text.split('\r\n'):
                if line.lower().startswith('set-cookie:'):
                    cookie_str = line.split(':', 1)[1].strip()
                    # 提取cookie名称和值
                    cookie_parts = cookie_str.split(';')[0].split('=', 1)
                    if len(cookie_parts) == 2:
                        self.cookies[cookie_parts[0]] = cookie_parts[1]
                        print(f"  Cookie: {cookie_parts[0]}")
            
            # 解码
            text = data.decode('utf-8', 'ignore')
            
            # 提取CSRF
            show_msg("", "", "", 43)
            success = self._extract_csrf(text)
            if success:
                print(f"✓ CSRF提取成功")
            else:
                print(f"✗ CSRF提取失败")
            
            return success
            
        except Exception as e:
            print(f"登录错误: {e}")
            import sys
            sys.print_exception(e)
            return False
    
    def router_scan_best_wifi(self):
        """调用路由器扫描API，获取信号最强的已知WiFi"""
        try:
            all_known_wifi = {}  # {ssid: {bssid: net_info}}
            
            show_msg("", "", "", 61)
            print("路由器扫描WiFi...")
            
            # 启动扫描
            payload = {
                'csrf': {'csrf_param': self.csrf_param, 'csrf_token': self.csrf_token},
                'data': {'action': 1}
            }
            body = self._json_dumps(payload)
            resp_text = self._http_post('/api/ntwk/wifiscan', body)
            
            # 更新CSRF
            resp_json = self._parse_json(resp_text)
            if resp_json and resp_json.get('csrf_param'):
                self.csrf_param = resp_json['csrf_param']
                self.csrf_token = resp_json['csrf_token']
            
            # 等待扫描完成（20秒），显示进度条
            show_msg("", "", "", 63)
            print("  等待扫描完成...")
            time.sleep(20)
            
            # 获取扫描结果
            show_msg("", "", "", 66)
            print("  获取结果...")
            resp_text = self._http_get('/api/ntwk/wifiscanresult')
            networks = self._parse_json(resp_text)
            
            if not networks or not isinstance(networks, list):
                print("  扫描无结果")
                return None
            
            show_msg("", "", "", 69)
            # 收集已知WiFi
            for net in networks:
                ssid = net.get('WifiSsid', '')
                if ssid in KNOWN_WIFI:
                    bssid = net.get('BSSID', '').upper().replace(':', '')
                    signal = int(net.get('WifiSignal', 0))
                    
                    if ssid not in all_known_wifi:
                        all_known_wifi[ssid] = {}
                    
                    # 保存WiFi信息
                    all_known_wifi[ssid][bssid] = {
                        'net': net,
                        'signal': signal
                    }
            
            # 显示所有找到的WiFi
            print("\n已知WiFi列表:")
            for ssid, bssids in all_known_wifi.items():
                for bssid, info in bssids.items():
                    signal = info['signal']
                    print(f"  {ssid}: {signal}% (BSSID: {bssid[:12]}...)")
            
            # 选择信号最强的WiFi
            best_wifi = None
            best_signal = 0
            
            for ssid, bssids in all_known_wifi.items():
                for bssid, info in bssids.items():
                    signal = info['signal']
                    if signal > best_signal:
                        best_signal = signal
                        best_wifi = {
                            'ssid': ssid,
                            'bssid': bssid,
                            'net': info['net'],
                            'signal': signal,
                            'password': KNOWN_WIFI[ssid]
                        }
            
            if best_wifi:
                print(f"\n✓ 最强信号: {best_wifi['ssid']} ({best_signal}%)")
                return best_wifi
            else:
                print("\n✗ 未找到已知WiFi")
                return None
            
        except Exception as e:
            print(f"路由器扫描错误: {e}")
            import sys
            sys.print_exception(e)
            return None
    
    def _http_get(self, path):
        """发送HTTP GET请求"""
        import socket
        
        host = self.base_url.replace('http://', '').split('/')[0]
        
        # 构造Cookie header
        cookie_str = '; '.join([f"{k}={v}" for k, v in self.cookies.items()])
        
        headers = f"GET {path} HTTP/1.1\r\n"
        headers += f"Host: {host}\r\n"
        headers += f"Accept: application/json\r\n"
        headers += f"X-Requested-With: XMLHttpRequest\r\n"
        headers += f"_ResponseFormat: JSON\r\n"
        headers += f"Referer: {self.base_url}/html/index.html\r\n"
        if cookie_str:
            headers += f"Cookie: {cookie_str}\r\n"
        if self.csrf_param and self.csrf_token:
            headers += f"{self.csrf_param}: {self.csrf_token}\r\n"
        headers += "Connection: close\r\n\r\n"
        
        s = socket.socket()
        s.settimeout(20)  # 超时20秒
        
        try:
            addr = socket.getaddrinfo(host, 80)[0][-1]
            s.connect(addr)
            s.send(headers.encode())
            
            # 接收响应
            data = b""
            no_data_count = 0
            
            while True:
                try:
                    chunk = s.recv(512)
                    if not chunk:
                        break
                    data += chunk
                    no_data_count = 0  # 收到数据，重置计数
                    
                    # 检查是否收到完整响应（JSON结尾）
                    if len(data) > 100 and (data.endswith(b'}') or data.endswith(b']')):
                        # 可能已经收到完整JSON，尝试解析
                        try:
                            text = data.decode('utf-8', 'ignore')
                            if '\r\n\r\n' in text:
                                json_part = text.split('\r\n\r\n', 1)[1]
                                if json_part.strip().endswith('}') or json_part.strip().endswith(']'):
                                    break  # 收到完整JSON
                        except:
                            pass
                    
                    if len(data) > 51200:  # 最多50KB
                        break
                        
                except Exception as e:
                    no_data_count += 1
                    if no_data_count >= 2:  # 连续2次超时就退出
                        break
            
            s.close()
            return data.decode('utf-8', 'ignore')
        except Exception as e:
            try:
                s.close()
            except:
                pass
            return ""
    
    def switch_repeater(self, target_net):
        """切换中继WiFi - 使用路由器扫描结果 - 支持重试"""
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    print(f"\n切换重试 {attempt + 1}/{max_retries}...")
                    show_msg("", "", "", 80 + attempt * 2)
                    time.sleep(2)
                
                ssid = target_net['ssid']
                password = target_net['password']
                net_info = target_net['net']
                
                # 获取公钥
                show_msg("", "", "", 81)
                print("\n获取RSA公钥...")
                if not self.get_enc_pubkey():
                    print("✗ 获取公钥失败")
                    if attempt < max_retries - 1:
                        continue
                    return False
                print("✓ 公钥获取成功")
                
                # 加密密码
                show_msg("", "", "", 84)
                print("加密密码...")
                pwd_encrypted = self._encrypt_password(password)
                print(f"✓ 密码加密成功 (长度: {len(pwd_encrypted)})")
                
                # 从路由器扫描结果获取参数
                auth_mode = net_info.get('WifiAuthMode', 'WPA2PSK')
                encryption = net_info.get('EncryptionType', 'AES')
                bssid = net_info.get('BSSID', '')
                channel = net_info.get('Channel', 0)
                
                # 构造payload
                dial_data = {
                    'AddManuel': 0,
                    'BSSID': bssid,
                    'Channel': channel,
                    'EncryptionType': encryption,
                    'WepEncyptionIndex': 1,
                    'WepEncyptionMode': '',
                    'WifiSsid': ssid,
                    'WifiAuthMode': auth_mode,
                    'wifiwisprpwd': pwd_encrypted,
                    'WepKey': '',
                }
                
                payload = {
                    'action': 'update',
                    'data': dial_data,
                    'csrf': {
                        'csrf_param': self.csrf_param,
                        'csrf_token': self.csrf_token
                    }
                }
                
                # 转JSON
                import json
                body = json.dumps(payload, separators=(',', ':'))
                
                display_name = get_display_name(ssid)
                show_msg("", "", "", 87)
                print(f"\n发送切换请求...")
                print(f"  SSID: {ssid}")
                print(f"  BSSID: {bssid}")
                print(f"  Channel: {channel}")
                print(f"  AuthMode: {auth_mode}")
                print(f"  Encryption: {encryption}")
                
                # 使用_http_post方法
                resp_text = self._http_post('/api/ntwk/RepeaterDial', body, 'application/json; charset=UTF-8;enp')
                
                show_msg("", "", "", 90)
                # 解析响应
                resp_json = self._parse_json(resp_text)
                if resp_json:
                    # 更新CSRF tokens
                    if resp_json.get('csrf_param'):
                        self.csrf_param = resp_json['csrf_param']
                        self.csrf_token = resp_json['csrf_token']
                    
                    # 检查errcode
                    errcode = resp_json.get('errcode', -1)
                    if errcode == 0:
                        print(f"✓ 切换成功")
                        return True
                    else:
                        print(f"✗ 切换失败: errcode={errcode}")
                        if attempt < max_retries - 1:
                            continue
                        return False
                else:
                    print(f"✗ 无法解析响应")
                    if attempt < max_retries - 1:
                        continue
                    return False
                
            except Exception as e:
                print(f"切换错误: {e}")
                if attempt < max_retries - 1:
                    print(f"将在2秒后重试...")
                    time.sleep(2)
                    continue
                else:
                    import sys
                    sys.print_exception(e)
                    return False
        
        return False

def show_msg(line1="", line2="", line3="", progress=0):
    """显示进度条（不显示文字）"""
    global screen_on
    if not screen_on:
        return
    oled.fill(0)
    # 只显示进度条在最底部
    if progress > 0:
        bar_width = int(72 * progress / 100)
        if bar_width > 0:
            # 绘制进度条主体（2像素高）
            oled.fill_rect(0, 38, bar_width, 2, 1)
    # 在100%位置（最右端）显示1x1像素高亮点
    oled.pixel(71, 38, 1)
    oled.show()

def show_progress(line1="", line2="", progress=0):
    """显示带进度的消息"""
    show_msg(line1, line2, "", progress)

def draw_checkmark():
    """绘制对钩图标（居中显示）"""
    global screen_on
    if not screen_on:
        return
    oled.fill(0)
    cx, cy, r = 36, 20, 12  # 居中位置，半径12
    # 绘制圆形
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 1):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r ** 2:
                oled.pixel(x, y, 1)
    # 绘制对钩
    check = [
        (cx-5, cy), (cx-4, cy+1), (cx-3, cy+2), (cx-2, cy+3),
        (cx-1, cy+2), (cx, cy+1), (cx+1, cy), (cx+2, cy-1),
        (cx+3, cy-2), (cx+4, cy-3), (cx+5, cy-4)
    ]
    for px, py in check:
        for dx in range(2):
            for dy in range(2):
                if 0 <= px+dx < 72 and 0 <= py+dy < 40:
                    oled.pixel(px+dx, py+dy, 0)
    # 底部进度条（100%）
    oled.fill_rect(0, 38, 72, 2, 1)
    oled.show()

def show_error(msg):
    """显示错误信息（中文）"""
    global screen_on
    if not screen_on:
        screen_on = True
        oled.poweron()
    
    oled.fill(0)
    # 显示错误信息（居中）
    text_width = draw_text_mixed(0, 12, msg)
    # 居中显示
    x = (72 - text_width) // 2
    oled.fill(0)
    draw_text_mixed(x, 12, msg)
    oled.show()
    print(f"错误: {msg}")

def show_success(ssid):
    """显示成功（只显示对钩和满进度条）"""
    draw_checkmark()

def reset_esp():
    """重启ESP32"""
    print("\n20秒后重启ESP32...")
    time.sleep(20)
    import machine
    machine.reset()

def turn_off_screen():
    """关闭屏幕"""
    global screen_on
    screen_on = False
    oled.poweroff()
    print("屏幕已关闭")

def screen_manager_loop():
    """屏幕管理循环（在完成后运行）"""
    global screen_off_time
    
    print("\n进入屏幕管理模式...")
    print("3分钟后自动关闭屏幕并进入深度睡眠")
    
    # 设置3分钟后关闭屏幕
    screen_off_time = time.time() + SCREEN_TIMEOUT
    
    while True:
        # 检查是否需要关闭屏幕并进入超低功耗
        current_time = time.time()
        if current_time >= screen_off_time:
            enter_deep_sleep()
        
        time.sleep(1)  # 1秒检查一次

def enter_deep_sleep():
    """进入超低功耗模式"""
    global screen_on
    
    print("\n进入超低功耗模式...")
    
    # 关闭屏幕
    screen_on = False
    oled.poweroff()
    
    # 进入深度睡眠（无唤醒源，需要按RESET键重启）
    from machine import deepsleep
    
    print("关闭屏幕，进入深度睡眠...")
    print("按RESET键重启设备")
    time.sleep(0.5)  # 等待串口输出
    deepsleep()

def scan_best_wifi():
    """扫描并返回信号最强的原始WiFi（排除中继器）"""
    show_msg("Scan...")
    print("扫描WiFi...")
    
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    time.sleep(1)
    
    networks = wlan.scan()
    print(f"找到 {len(networks)} 个WiFi")
    
    best = None
    best_rssi = -999
    
    # 按SSID分组
    ssid_groups = {}
    for net in networks:
        ssid = net[0].decode('utf-8')
        if ssid in KNOWN_WIFI:
            rssi = net[3]
            bssid = ubinascii.hexlify(net[1], ':').decode()
            channel = net[2]
            security = net[4]  # 安全类型
            
            # 解析安全类型
            auth_mode = 'OPEN'
            encryption = 'NONE'
            if security == 0:
                auth_mode = 'OPEN'
                encryption = 'NONE'
            elif security == 1:
                auth_mode = 'WEP'
                encryption = 'WEP'
            elif security == 2:
                auth_mode = 'WPAPSK'
                encryption = 'TKIP'
            elif security == 3:
                auth_mode = 'WPA2PSK'
                encryption = 'AES'
            elif security == 4:
                auth_mode = 'WPAPSKWPA2PSK'
                encryption = 'TKIPAES'
            elif security == 5:
                auth_mode = 'WPA2PSK'
                encryption = 'AES'
            
            if ssid not in ssid_groups:
                ssid_groups[ssid] = []
            
            ssid_groups[ssid].append({
                'bssid': bssid,
                'channel': channel,
                'rssi': rssi,
                'auth_mode': auth_mode,
                'encryption': encryption
            })
    
    # 处理每个SSID
    for ssid, aps in ssid_groups.items():
        if len(aps) > 1:
            # 有多个AP：选择信号弱的（原始WiFi），忽略信号强的（中继器）
            aps_sorted = sorted(aps, key=lambda x: x['rssi'])
            original_wifi = aps_sorted[0]  # 信号最弱的是原始WiFi
            repeater_wifi = aps_sorted[-1]  # 信号最强的是中继器
            
            print(f"  {ssid}:")
            print(f"    原始WiFi: {original_wifi['rssi']} dBm (Ch:{original_wifi['channel']})")
            print(f"    中继器: {repeater_wifi['rssi']} dBm (忽略)")
            
            # 只考虑原始WiFi
            if original_wifi['rssi'] > best_rssi:
                best_rssi = original_wifi['rssi']
                best = {
                    'ssid': ssid,
                    'password': KNOWN_WIFI[ssid],
                    'bssid': original_wifi['bssid'],
                    'channel': original_wifi['channel'],
                    'rssi': original_wifi['rssi'],
                    'auth_mode': original_wifi['auth_mode'],
                    'encryption': original_wifi['encryption']
                }
        else:
            # 只有一个AP
            ap = aps[0]
            print(f"  {ssid}: {ap['rssi']} dBm (Ch:{ap['channel']})")
            
            if ap['rssi'] > best_rssi:
                best_rssi = ap['rssi']
                best = {
                    'ssid': ssid,
                    'password': KNOWN_WIFI[ssid],
                    'bssid': ap['bssid'],
                    'channel': ap['channel'],
                    'rssi': ap['rssi'],
                    'auth_mode': ap['auth_mode'],
                    'encryption': ap['encryption']
                }
    
    return best

def connect_any_known_wifi():
    """连接到中继器WiFi（通过固定BSSID识别）"""
    show_msg("", "", "", 10)  # 显示10%进度
    print("扫描并连接到中继器WiFi...")
    
    wlan = network.WLAN(network.STA_IF)
    
    # 彻底重置WiFi模块
    if wlan.isconnected():
        print("断开现有连接...")
        wlan.disconnect()
        time.sleep(2)
    
    wlan.active(False)
    time.sleep(1)
    wlan.active(True)
    time.sleep(2)  # 给WiFi模块更多初始化时间
    
    # 扫描WiFi
    print("扫描WiFi...")
    networks = wlan.scan()
    
    # 查找中继器（通过固定BSSID）
    repeater_wifi = None
    other_wifi = []
    
    for net in networks:
        ssid = net[0].decode('utf-8')
        if ssid in KNOWN_WIFI:
            rssi = net[3]
            bssid = ubinascii.hexlify(net[1], ':').decode()
            channel = net[2]
            
            # 检查是否是中继器的固定BSSID
            if bssid.lower() == REPEATER_BSSID.lower():
                repeater_wifi = {
                    'ssid': ssid,
                    'password': KNOWN_WIFI[ssid],
                    'rssi': rssi,
                    'channel': channel,
                    'bssid': bssid
                }
                print(f"  ✓ 中继器: {ssid} ({rssi}dBm, BSSID:{bssid})")
            else:
                other_wifi.append({
                    'ssid': ssid,
                    'password': KNOWN_WIFI[ssid],
                    'rssi': rssi,
                    'channel': channel,
                    'bssid': bssid
                })
                print(f"  原始WiFi: {ssid} ({rssi}dBm, BSSID:{bssid})")
    
    # 扫描后等待10秒，让WiFi模块完全稳定
    print("等待WiFi模块稳定...")
    time.sleep(10)
    
    # 优先连接中继器，支持重试
    if repeater_wifi:
        ssid = repeater_wifi['ssid']
        password = repeater_wifi['password']
        rssi = repeater_wifi['rssi']
        bssid = repeater_wifi['bssid']
        
        # 预连接：先尝试连接一次来"唤醒"WiFi模块，不等待结果
        print("预连接WiFi模块...")
        wlan.connect(ssid, password)
        time.sleep(3)
        if wlan.isconnected():
            wlan.disconnect()
            time.sleep(1)
        
        # 尝试连接最多3次
        for attempt in range(3):
            if attempt > 0:
                print(f"\n第{attempt + 1}次尝试连接...")
            
            print(f"连接WiFi: {ssid} ({rssi}dBm, BSSID:{bssid})")
            display_name = get_display_name(ssid)
            
            # 显示重试次数
            if attempt == 0:
                show_msg("", "", "", 20)  # 20%进度
            else:
                show_msg("", "", "", 20 + attempt * 5)  # 重试时增加进度
            
            # 断开现有连接（不重置WiFi模块）
            if wlan.isconnected():
                wlan.disconnect()
                time.sleep(2)
            
            # 开始连接
            wlan.connect(ssid, password)
            time.sleep(1)  # 给connect命令一点时间
            
            # 等待连接，最多20秒
            for i in range(20):
                if wlan.isconnected():
                    ip = wlan.ifconfig()[0]
                    gateway = wlan.ifconfig()[2]
                    print(f"✓ 连接成功: {ip}, 网关: {gateway}")
                    return True
                
                if i % 10 == 9:  # 每10秒打印一次
                    print(f"  等待连接... {i+1}秒")
                time.sleep(1)
            
            print(f"✗ 第{attempt + 1}次连接超时")
            
            # 如果不是最后一次，等待一下再重试
            if attempt < 2:
                time.sleep(2)
        
        print("✗ 连接失败")
        show_msg("连接", "失败")
        return False
    
    # 如果没找到中继器，尝试连接信号最强的已知WiFi
    if other_wifi:
        print("\n未找到中继器BSSID，尝试连接信号最强的WiFi")
        other_wifi.sort(key=lambda x: x['rssi'], reverse=True)
        
        wifi = other_wifi[0]  # 选择信号最强的
        ssid = wifi['ssid']
        password = wifi['password']
        rssi = wifi['rssi']
        
        print(f"连接: {ssid} ({rssi}dBm)")
        display_name = get_display_name(ssid)
        show_msg("连接", display_name)
        
        if wlan.isconnected():
            wlan.disconnect()
            time.sleep(2)
        
        wlan.connect(ssid, password)
        
        for i in range(40):
            if wlan.isconnected():
                ip = wlan.ifconfig()[0]
                gateway = wlan.ifconfig()[2]
                print(f"✓ 连接成功: {ip}, 网关: {gateway}")
                return True
            time.sleep(0.5)
    
    print("✗ 连接失败")
    show_msg("连接", "失败")
    return False

def main():
    print("\n=== ESP32-C6 WiFi Auto Switch V2 ===\n")
    
    # 初始化屏幕显示，显示启动进度
    show_msg("", "", "", 5)  # 显示5%进度
    
    success = False
    error_msg = ""
    
    try:
        # 1. 连接到任何已知WiFi（可能是中继器）
        if not connect_any_known_wifi():
            error_msg = "连接超时"
            show_error(error_msg)
            reset_esp()
            return
        
        # 获取当前连接的WiFi
        wlan = network.WLAN(network.STA_IF)
        current_ssid = wlan.config('essid')
        print(f"当前连接: {current_ssid}")
        
        time.sleep(1)
        
        # 2. 登录路由器（完整SCRAM认证）
        show_msg("", "", "", 40)  # 40%进度
        router = SimpleRouter()
        
        if not router.login_full():
            error_msg = "登录超时"
            show_error(error_msg)
            reset_esp()
            return
        
        print("✓ 登录成功\n")
        time.sleep(0.5)
        
        # 3. 使用路由器扫描获取最强WiFi
        show_msg("", "", "", 60)  # 60%进度
        best_wifi = router.router_scan_best_wifi()
        
        if not best_wifi:
            error_msg = "扫描超时"
            show_error(error_msg)
            reset_esp()
            return
        
        # 4. 检查是否需要切换
        if current_ssid == best_wifi['ssid']:
            print(f"\n✓ 当前已是最强信号: {best_wifi['ssid']}")
            show_success(best_wifi['ssid'])
            print("\n完成！")
            success = True
        else:
            print(f"\n需要切换: {current_ssid} -> {best_wifi['ssid']}")
            
            # 5. 切换WiFi到最强信号
            show_msg("", "", "", 80)  # 80%进度
            if router.switch_repeater(best_wifi):
                time.sleep(2)
                show_success(best_wifi['ssid'])
                print("\n完成！")
                success = True
            else:
                error_msg = "切换超时"
                show_error(error_msg)
                reset_esp()
                return
        
    except Exception as e:
        print(f"错误: {e}")
        import sys
        sys.print_exception(e)
        error_msg = "系统错误"
        show_error(error_msg)
        reset_esp()
        return
    
    # 如果成功完成，进入屏幕管理循环
    if success:
        screen_manager_loop()

if __name__ == "__main__":
    main()
