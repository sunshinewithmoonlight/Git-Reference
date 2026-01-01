#!/usr/bin/env python3
"""
搜狗细胞词库(.scel)转换并导入 ibus-libpinyin 用户词库
用法: python scel_to_ibus.py <词库.scel> [更多词库.scel ...]
"""

import struct
import sqlite3
import sys
import os
from pathlib import Path

USER_DB = Path.home() / ".cache/ibus/libpinyin/table-user.db"

# 拼音表
PINYIN_TABLE = {}

def read_scel(filepath):
    """解析 .scel 文件，返回 [(词语, 拼音), ...]"""
    words = []
    with open(filepath, 'rb') as f:
        data = f.read()
    
    # 检查文件头
    if data[:4] != b'\x40\x15\x00\x00':
        print(f"警告: {filepath} 可能不是有效的 scel 文件")
    
    # 读取拼音表 (从 0x1540 开始)
    pinyin_offset = 0x1540
    pinyin_count = struct.unpack('<H', data[0x1540:0x1542])[0] if len(data) > 0x1542 else 0
    
    # 构建拼音索引表
    pos = 0x1544
    pinyin_map = {}
    for i in range(pinyin_count):
        if pos + 2 > len(data):
            break
        idx = struct.unpack('<H', data[pos:pos+2])[0]
        pos += 2
        length = struct.unpack('<H', data[pos:pos+2])[0]
        pos += 2
        pinyin = data[pos:pos+length].decode('utf-16-le', errors='ignore').rstrip('\x00')
        pos += length
        pinyin_map[idx] = pinyin
    
    # 读取词库 (从 0x2628 开始)
    word_offset = 0x2628
    pos = word_offset
    
    while pos < len(data):
        try:
            # 同音词数量
            if pos + 2 > len(data):
                break
            same_count = struct.unpack('<H', data[pos:pos+2])[0]
            pos += 2
            
            # 拼音索引长度
            if pos + 2 > len(data):
                break
            pinyin_len = struct.unpack('<H', data[pos:pos+2])[0]
            pos += 2
            
            # 读取拼音索引
            if pos + pinyin_len > len(data):
                break
            pinyin_indices = []
            for j in range(pinyin_len // 2):
                idx = struct.unpack('<H', data[pos+j*2:pos+j*2+2])[0]
                pinyin_indices.append(idx)
            pos += pinyin_len
            
            # 组合拼音
            pinyin_str = "'".join(pinyin_map.get(idx, '') for idx in pinyin_indices)
            
            # 读取同音词
            for _ in range(same_count):
                if pos + 2 > len(data):
                    break
                word_len = struct.unpack('<H', data[pos:pos+2])[0]
                pos += 2
                
                if pos + word_len > len(data):
                    break
                word = data[pos:pos+word_len].decode('utf-16-le', errors='ignore').rstrip('\x00')
                pos += word_len
                
                # 跳过扩展数据
                if pos + 2 > len(data):
                    break
                ext_len = struct.unpack('<H', data[pos:pos+2])[0]
                pos += 2 + ext_len
                
                if word and pinyin_str:
                    words.append((word, pinyin_str))
        except Exception as e:
            break
    
    return words

def import_to_ibus(words, db_path=USER_DB):
    """导入词库到 ibus-libpinyin 用户数据库"""
    if not db_path.exists():
        print(f"错误: 用户词库不存在: {db_path}")
        print("请先使用 ibus-libpinyin 输入一些内容以创建词库")
        return 0
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 获取当前最大 ID
    cursor.execute("SELECT MAX(id) FROM phrases")
    max_id = cursor.fetchone()[0] or 0
    
    imported = 0
    for word, pinyin in words:
        # 检查是否已存在
        cursor.execute("SELECT id FROM phrases WHERE phrase = ? AND tabkeys = ?", (word, pinyin))
        if cursor.fetchone():
            continue
        
        max_id += 1
        cursor.execute("INSERT INTO phrases (id, tabkeys, phrase, freq) VALUES (?, ?, ?, ?)",
                      (max_id, pinyin, word, 100))
        imported += 1
    
    conn.commit()
    conn.close()
    return imported

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n示例:")
        print("  python scel_to_ibus.py 网络流行新词.scel")
        print("  python scel_to_ibus.py *.scel")
        print(f"\n用户词库位置: {USER_DB}")
        sys.exit(1)
    
    total_words = []
    for filepath in sys.argv[1:]:
        if not os.path.exists(filepath):
            print(f"文件不存在: {filepath}")
            continue
        
        print(f"解析: {filepath}")
        words = read_scel(filepath)
        print(f"  提取到 {len(words)} 个词条")
        total_words.extend(words)
    
    if total_words:
        print(f"\n总计 {len(total_words)} 个词条，正在导入...")
        imported = import_to_ibus(total_words)
        print(f"成功导入 {imported} 个新词条")
        print("\n请重启 ibus 使词库生效:")
        print("  ibus restart")

if __name__ == "__main__":
    main()
