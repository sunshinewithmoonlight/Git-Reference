#!/usr/bin/env python3
"""
生成缺失的中文字模（16x16像素）
"""

from PIL import Image, ImageDraw, ImageFont

# 需要生成的字符
chars = "移动柏连接扫描登录切换成功失败错误无重试启等待获取解析公钥加密发送验证计算认"

# 字体文件路径
font_path = "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"

try:
    font = ImageFont.truetype(font_path, 16)
except:
    print(f"无法加载字体: {font_path}")
    print("尝试使用系统默认字体...")
    font = ImageFont.load_default()

print("CHINESE_FONTS_16x16 = {")

for char in chars:
    # 创建16x16图像
    img = Image.new('1', (16, 16), 0)
    draw = ImageDraw.Draw(img)
    
    # 绘制字符
    draw.text((0, -2), char, font=font, fill=1)
    
    # 转换为字节数组
    font_data = []
    for y in range(16):
        row_bits = 0
        for x in range(16):
            if img.getpixel((x, y)):
                row_bits |= (1 << (15 - x))
        
        byte_high = (row_bits >> 8) & 0xFF
        byte_low = row_bits & 0xFF
        font_data.append(f"0x{byte_high:02X},0x{byte_low:02X}")
    
    print(f"    '{char}': [")
    for i in range(0, len(font_data), 2):
        if i + 1 < len(font_data):
            print(f"        {font_data[i]}, {font_data[i+1]},")
        else:
            print(f"        {font_data[i]},")
    print("    ],")

print("}")
