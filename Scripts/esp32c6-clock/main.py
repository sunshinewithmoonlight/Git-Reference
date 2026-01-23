"""
ESP32-C6 OLED 网络时钟
自动连接WiFi并显示圆形时钟
"""

from machine import Pin, SoftI2C, RTC
import ssd1306
import network
import time
import ntptime
import math

# WiFi配置
WIFI_SSID = "ShiningPort"
WIFI_PASSWORD = "@congzheng"

# 时区偏移（中国是UTC+8）
TIMEZONE_OFFSET = 8 * 3600

# 配置文件路径
CONFIG_FILE = 'clock_config.txt'

# BOOT按键（GPIO9）
BOOT_BUTTON = 9

# 初始化OLED
i2c = SoftI2C(scl=Pin(0), sda=Pin(1), freq=100000)
oled = ssd1306.SSD1306_I2C(72, 40, i2c, addr=0x3C)

# 全局变量：显示方向（0=0°, 1=180°）
display_rotation = 0

def load_config():
    """加载配置"""
    global display_rotation
    try:
        with open(CONFIG_FILE, 'r') as f:
            config = f.read().strip()
            display_rotation = int(config) % 2  # 只支持0和1
            print(f'加载配置: 旋转={display_rotation * 180}°')
    except:
        print('配置文件不存在，使用默认设置')
        display_rotation = 0

def save_config():
    """保存配置"""
    try:
        with open(CONFIG_FILE, 'w') as f:
            f.write(str(display_rotation))
        print(f'保存配置: 旋转={display_rotation * 180}°')
    except Exception as e:
        print(f'保存配置失败: {e}')

def apply_rotation():
    """应用显示旋转"""
    if display_rotation == 0:
        oled.rotate(False)
        print('显示方向: 0°')
    else:
        oled.rotate(True)
        print('显示方向: 180°')

def check_boot_button():
    """检查BOOT按键，返回True表示需要旋转"""
    button = Pin(BOOT_BUTTON, Pin.IN, Pin.PULL_UP)
    # 按键按下时为低电平
    if button.value() == 0:
        print('检测到BOOT按键按下')
        # 等待按键释放
        while button.value() == 0:
            time.sleep(0.05)
        return True
    return False

def show_progress(progress, msg, sub_progress=0):
    """显示平滑进度条
    progress: 0-100的整数进度
    msg: 当前步骤提示
    sub_progress: 0-1的小数，用于平滑动画
    """
    oled.fill(0)
    
    # 步骤提示作为标题
    if msg:
        # 居中显示
        text_width = len(msg) * 8
        x = (72 - text_width) // 2
        oled.text(msg, x, 8)
    
    # 进度条
    bar_width = 60
    bar_height = 8
    bar_x = 6
    bar_y = 22
    
    # 外框
    oled.rect(bar_x, bar_y, bar_width, bar_height, 1)
    
    # 填充进度（包含子进度）
    total_progress = progress + sub_progress
    fill_width = int((total_progress / 100) * (bar_width - 2))
    if fill_width > 0:
        oled.fill_rect(bar_x + 1, bar_y + 1, fill_width, bar_height - 2, 1)
    
    oled.show()

def check_button_during_boot():
    """启动过程中检查按键"""
    button = Pin(BOOT_BUTTON, Pin.IN, Pin.PULL_UP)
    if button.value() == 0:
        global display_rotation
        print('检测到BOOT按键，翻转屏幕')
        display_rotation = (display_rotation + 1) % 2
        save_config()
        apply_rotation()
        # 等待按键释放
        while button.value() == 0:
            time.sleep(0.05)
        time.sleep(0.1)
        return True
    return False

def show_message(msg, line=1):
    """显示消息"""
    oled.fill(0)
    y = line * 10
    oled.text(msg[:9], 0, y)
    oled.show()

def draw_digit(x, y, digit):
    """绘制窄数字（5x7像素）"""
    # 数字字模（5x7）
    digits = {
        '0': [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        '1': [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
        '2': [0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F],
        '3': [0x0E, 0x11, 0x01, 0x0E, 0x01, 0x11, 0x0E],
        '4': [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
        '5': [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
        '6': [0x0E, 0x10, 0x10, 0x1E, 0x11, 0x11, 0x0E],
        '7': [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
        '8': [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
        '9': [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x01, 0x0E],
        ':': [0x00, 0x00, 0x04, 0x00, 0x04, 0x00, 0x00],
        '/': [0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10],
        ' ': [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
    }
    
    if digit not in digits:
        return 5
    
    pattern = digits[digit]
    for row in range(7):
        bits = pattern[row]
        for col in range(5):
            if bits & (1 << (4 - col)):
                px = x + col
                py = y + row
                if 0 <= px < 72 and 0 <= py < 40:
                    oled.pixel(px, py, 1)
    
    return 5  # 返回字符宽度

def draw_text(x, y, text):
    """绘制窄字符串"""
    offset = 0
    for char in text:
        width = draw_digit(x + offset, y, char)
        offset += width + 1  # 字符间距1像素
    return offset

def connect_wifi():
    """连接WiFi（平滑进度）"""
    print('连接WiFi...')
    
    try:
        # 步骤1: 初始化WiFi (0-20%)
        for i in range(21):
            check_button_during_boot()  # 检查按键
            show_progress(i, 'WiFi Init', 0)
            time.sleep(0.03)
        
        wlan = network.WLAN(network.STA_IF)
        wlan.active(False)
        time.sleep(0.1)
        wlan.active(True)
        time.sleep(0.3)
        
        # 步骤2: 开始连接 (20-30%)
        for i in range(20, 31):
            check_button_during_boot()  # 检查按键
            show_progress(i, 'Connecting', 0)
            time.sleep(0.03)
        
        print(f'尝试连接: {WIFI_SSID}')
        
        if not wlan.isconnected():
            wlan.connect(WIFI_SSID, WIFI_PASSWORD)
            
            # 步骤3: 等待连接 (30-80%)，保持相同速度
            for step in range(50):  # 30到80，共50步
                check_button_during_boot()  # 检查按键
                
                if wlan.isconnected():
                    # 连接成功，快速完成剩余进度
                    for remaining in range(30 + step, 80):
                        check_button_during_boot()  # 检查按键
                        show_progress(remaining, 'Connecting', 0)
                        time.sleep(0.01)
                    break
                
                current_progress = 30 + step
                show_progress(current_progress, 'Connecting', 0)
                
                status = wlan.status()
                if step % 10 == 0:  # 每10步打印一次
                    print(f'状态: {status}, 进度: {current_progress}%')
                
                time.sleep(0.03)  # 和其他步骤相同的速度
            
            if not wlan.isconnected():
                status = wlan.status()
                print(f'连接失败，状态码: {status}')
                show_message('Failed!', 1)
                time.sleep(2)
                return False
        
        # 步骤4: 连接成功 (80-90%)
        ip = wlan.ifconfig()[0]
        print(f'WiFi已连接: {ip}')
        
        for i in range(80, 91):
            check_button_during_boot()  # 检查按键
            show_progress(i, 'Connected', 0)
            time.sleep(0.03)
        
        return True
        
    except Exception as e:
        print(f'WiFi错误: {e}')
        show_message('WiFi Err', 1)
        time.sleep(2)
        return False

def sync_time():
    """同步网络时间（平滑进度）"""
    print('同步时间...')
    
    try:
        # 步骤5: 同步时间 (90-100%)
        for i in range(90, 96):
            check_button_during_boot()  # 检查按键
            show_progress(i, 'Sync Time', 0)
            time.sleep(0.03)
        
        # 设置NTP服务器
        ntptime.host = 'ntp.aliyun.com'
        ntptime.settime()
        
        for i in range(96, 101):
            check_button_during_boot()  # 检查按键
            show_progress(i, 'Sync Time', 0)
            time.sleep(0.03)
        
        print('时间同步成功')
        time.sleep(0.3)
        
        return True
    except Exception as e:
        print(f'时间同步失败: {e}')
        show_message('Time Err', 1)
        time.sleep(2)
        return False

def draw_clock():
    """绘制圆形时钟"""
    rtc = RTC()
    
    # 设置BOOT按键
    button = Pin(BOOT_BUTTON, Pin.IN, Pin.PULL_UP)
    last_button_state = 1
    button_press_time = 0
    
    frame_count = 0  # 帧计数器
    
    while True:
        try:
            # 每帧都检查按键（快速响应）
            button_state = button.value()
            
            # 检测按键按下（下降沿）
            if button_state == 0 and last_button_state == 1:
                button_press_time = time.ticks_ms()
                print('BOOT按键按下')
            
            # 检测按键释放（上升沿）
            if button_state == 1 and last_button_state == 0:
                press_duration = time.ticks_diff(time.ticks_ms(), button_press_time)
                if press_duration > 50:  # 防抖：至少按下50ms
                    global display_rotation
                    print(f'BOOT按键释放，翻转180° (按下时长: {press_duration}ms)')
                    display_rotation = (display_rotation + 1) % 2
                    save_config()
                    apply_rotation()
            
            last_button_state = button_state
            
            # 每10帧更新一次时钟显示（约1秒）
            if frame_count % 10 == 0:
                # 获取当前时间（UTC）
                year, month, day, weekday, hour, minute, second, subsecond = rtc.datetime()
                
                # 转换为本地时间（UTC+8）
                timestamp = time.mktime((year, month, day, hour, minute, second, 0, 0))
                local_time = time.localtime(timestamp + TIMEZONE_OFFSET)
                
                hour = local_time[3]
                minute = local_time[4]
                second = local_time[5]
                month = local_time[1]
                day = local_time[2]
                
                oled.fill(0)
                
                # 绘制时钟（0度和180度布局相同，由硬件rotate处理）
                draw_clock_layout(hour, minute, second, month, day)
                
                oled.show()
            
            frame_count += 1
            
            # 短暂sleep，保持按键响应灵敏
            time.sleep(0.05)  # 50ms，每秒检查20次
            
        except KeyboardInterrupt:
            print('\n时钟停止')
            break
        except Exception as e:
            print(f'错误: {e}')
            time.sleep(1)

def draw_clock_layout(hour, minute, second, month, day):
    """绘制时钟布局（横屏）"""
    # 时钟在左侧
    cx, cy = 20, 20
    radius = 19
    draw_clock_face(cx, cy, radius, hour, minute, second)
    
    # 文字在右侧（右对齐）
    am_pm = 'AM' if hour < 12 else 'PM'
    oled.text(am_pm, 56, 2)
    
    hour_12 = (hour % 12) if (hour % 12) > 0 else 12
    time_str = f'{hour_12:2d}:{minute:02d}'
    time_width = len(time_str) * 6
    draw_text(72 - time_width, 14, time_str)
    
    date_str = f'{month}/{day}'
    date_width = len(date_str) * 6
    draw_text(72 - date_width, 32, date_str)

def draw_clock_face(cx, cy, radius, hour, minute, second):
    """绘制时钟表盘"""
    # 画表盘外圈
    for angle in range(0, 360, 6):
        rad = math.radians(angle)
        x = int(cx + radius * math.cos(rad - math.pi/2))
        y = int(cy + radius * math.sin(rad - math.pi/2))
        if 0 <= x < 72 and 0 <= y < 40:
            oled.pixel(x, y, 1)
    
    # 画12个小时刻度
    for h in range(12):
        angle = h * 30 - 90
        rad = math.radians(angle)
        x1 = int(cx + (radius-1) * math.cos(rad))
        y1 = int(cy + (radius-1) * math.sin(rad))
        x2 = int(cx + (radius-3) * math.cos(rad))
        y2 = int(cy + (radius-3) * math.sin(rad))
        if 0 <= x1 < 72 and 0 <= y1 < 40 and 0 <= x2 < 72 and 0 <= y2 < 40:
            oled.line(x1, y1, x2, y2, 1)
    
    # 时针
    hour_12 = hour % 12
    hour_angle = (hour_12 * 30 + minute * 0.5) - 90
    hour_rad = math.radians(hour_angle)
    hour_len = int(radius * 0.5)
    hx = int(cx + hour_len * math.cos(hour_rad))
    hy = int(cy + hour_len * math.sin(hour_rad))
    oled.line(cx, cy, hx, hy, 1)
    
    # 分针
    minute_angle = minute * 6 - 90
    minute_rad = math.radians(minute_angle)
    minute_len = int(radius * 0.75)
    mx = int(cx + minute_len * math.cos(minute_rad))
    my = int(cy + minute_len * math.sin(minute_rad))
    oled.line(cx, cy, mx, my, 1)
    
    # 秒针
    second_angle = second * 6 - 90
    second_rad = math.radians(second_angle)
    second_len = int(radius * 0.9)
    sx = int(cx + second_len * math.cos(second_rad))
    sy = int(cy + second_len * math.sin(second_rad))
    oled.line(cx, cy, sx, sy, 1)
    
    # 中心点
    oled.fill_rect(cx-1, cy-1, 2, 2, 1)

# ========== 主程序 ==========
print('\n' + '='*50)
print('ESP32-C6 网络时钟')
print('='*50)

try:
    # 加载配置
    load_config()
    
    # 检查启动时是否按下BOOT键
    if check_boot_button():
        print('启动时检测到BOOT按键，翻转180°')
        display_rotation = (display_rotation + 1) % 2
        save_config()
    
    # 应用显示旋转
    apply_rotation()
    
    # 连接WiFi（包含动态进度 0-90%）
    if connect_wifi():
        # 同步时间（90-100%）
        if sync_time():
            # 显示时钟
            print('开始显示时钟...')
            print('提示: 按BOOT键可翻转显示方向')
            draw_clock()
        else:
            print('时间同步失败，无法显示时钟')
    else:
        print('WiFi连接失败')
        
except Exception as e:
    print(f'程序错误: {e}')
    show_message('Error!', 1)
    time.sleep(3)

print('\n程序结束')
oled.fill(0)
oled.show()
