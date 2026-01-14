import urequests
import time
from machine import SoftI2C, Pin
import framebuf

# SSD1306 驱动
class SSD1306(framebuf.FrameBuffer):
    def __init__(self, width, height, external_vcc):
        self.width = width
        self.height = height
        self.x_offset = 30
        self.external_vcc = external_vcc
        self.pages = self.height // 8
        self.buffer = bytearray(self.pages * self.width)
        super().__init__(self.buffer, self.width, self.height, framebuf.MONO_VLSB)
        self.init_display()

    def init_display(self):
        hex_values = [
            0xAE, 0xD5, 0xF0, 0xA8, 0x27, 0xD3, 0x0c, 0x40,
            0x8d, 0x14, 0x20, 0x02, 0xa1, 0xc8, 0xDA, 0x12,
            0xAD, 0x30, 0x81, 0xFF, 0xD9, 0x22, 0xDB, 0x20,
            0xA4, 0xA6, 0xAF
        ]
        for cmd in hex_values:
            self.write_cmd(cmd)
        self.fill(0)
        self.show()

    def show(self):
        for row in range(8):
            self.set_cursor(0, row)
            for col in range(128):
                self.write_data(self.buffer[(128*row+col)])

    def set_cursor(self, x, y):
        self.write_cmd(0xb0+y)
        self.write_cmd(((x+self.x_offset)&0xf0) >> 4 | 0x10)
        self.write_cmd((x+self.x_offset)&0x0f)

    def display_off(self):
        self.write_cmd(0xAE)

    def display_on(self):
        self.write_cmd(0xAF)

class SSD1306_I2C(SSD1306):
    def __init__(self, i2c, width=128, height=64, addr=0x3C, external_vcc=False):
        self.i2c = i2c
        self.addr = addr
        self.temp = bytearray(2)
        super().__init__(width, height, external_vcc)

    def write_cmd(self, cmd):
        self.temp[0] = 0x00
        self.temp[1] = cmd
        self.i2c.writeto(self.addr, self.temp)

    def write_data(self, data):
        self.temp[0] = 0x40
        self.temp[1] = data
        self.i2c.writeto(self.addr, self.temp)

def get_public_ip():
    try:
        r = urequests.get("http://ip-api.com/line/?fields=query")
        ip = r.text.strip()
        r.close()
        return ip
    except:
        return None

def read_last_ip():
    """读取上次推送的IP"""
    try:
        with open("last_ip.txt", "r") as f:
            return f.read().strip()
    except:
        return None

def save_last_ip(ip):
    """保存已推送的IP"""
    with open("last_ip.txt", "w") as f:
        f.write(ip)

def push_message(ip):
    """推送IP消息，失败重试最多5次，间隔1分钟"""
    url = "http://api.chuckfang.com/test1221/IP%E5%8F%98%E5%8A%A8%E9%80%9A%E7%9F%A5/" + ip
    for i in range(5):
        try:
            r = urequests.get(url)
            if r.status_code == 200:
                r.close()
                return True
            r.close()
        except:
            pass
        if i < 4:
            time.sleep(60)
    return False

def show_ip(oled, ip):
    """显示IP到屏幕"""
    oled.display_on()
    oled.fill(0)
    oled.text("IP:", 0, 0)
    oled.text(ip[:9], 0, 12)
    if len(ip) > 9:
        oled.text(ip[9:], 0, 22)
    oled.show()

# 初始化
i2c = SoftI2C(scl=Pin(6), sda=Pin(5))
oled = SSD1306_I2C(i2c)
btn = Pin(9, Pin.IN, Pin.PULL_UP)  # BOOT按键

# 启动时获取IP
oled.fill(0)
oled.text("Getting", 0, 0)
oled.text("IP...", 0, 12)
oled.show()

time.sleep(2)
current_ip = get_public_ip()
last_pushed_ip = read_last_ip()

if current_ip:
    show_ip(oled, current_ip)
    time.sleep(3)
    oled.display_off()
    # 只有IP与上次推送的不同时才推送
    if current_ip != last_pushed_ip:
        if push_message(current_ip):
            save_last_ip(current_ip)
else:
    oled.fill(0)
    oled.text("Failed", 0, 0)
    oled.show()
    time.sleep(3)
    oled.display_off()

# 主循环
last_check = time.time()
CHECK_INTERVAL = 600  # 10分钟

while True:
    # 检测BOOT按键
    if btn.value() == 0:
        time.sleep(0.05)  # 消抖
        if btn.value() == 0:
            if current_ip:
                show_ip(oled, current_ip)
            else:
                oled.display_on()
                oled.fill(0)
                oled.text("No IP", 0, 0)
                oled.show()
            time.sleep(3)
            oled.display_off()
            while btn.value() == 0:  # 等待松开
                time.sleep(0.1)
    
    # 每10分钟检测IP变动
    if time.time() - last_check >= CHECK_INTERVAL:
        new_ip = get_public_ip()
        if new_ip and new_ip != current_ip:
            current_ip = new_ip
            if push_message(current_ip):
                save_last_ip(current_ip)
        last_check = time.time()
    
    time.sleep(0.1)
