# Scripts 脚本说明文档

本目录包含多个实用脚本，涵盖音视频转换、网络工具等功能。

---

## 音视频处理

### mp4->aac.py
批量将 MP4 视频文件转换为 AAC 音频。

```bash
python mp4->aac.py <目录路径>
```

**功能：**
- 优先直接复制音频流（无损）
- 复制失败时自动转码为 192kbps AAC

**依赖：** `ffmpeg`

---

### audio-combiner.py
合并目录中的 AAC 音频文件，每个输出文件不超过 3 小时。

```bash
python audio-combiner.py <目录路径>
```

**输出：** `combined_1.aac`, `combined_2.aac`, ...

**依赖：** `ffmpeg`, `ffprobe`

---

## 文件管理

### file-renaming-script.py
根据文本文件中的顺序批量重命名 MP4 文件。

```bash
python file-renaming-script.py <视频文件夹> <顺序文本文件>
```

**功能：**
- 从文本文件中提取文件名出现顺序
- 按顺序添加数字前缀（如 `01 视频名.mp4`）

---

### update_filenames_with_creation_date.py.py
为文件名添加创建日期前缀（YYMMDD 格式）。

```bash
python update_filenames_with_creation_date.py.py <文件夹路径>
```

**示例：** `document.pdf` → `260101.document.pdf`

**注意：** 仅支持 macOS（使用 `st_birthtime`）

---

## 网络工具

### huawei_router_login.py
华为路由器 TC7001 登录脚本，使用 SCRAM-SHA-256 认证。

```bash
python huawei_router_login.py
```

**功能：**
- 自动登录路由器管理界面
- 获取系统信息、WLAN 配置
- 扫描周围 WiFi 网络

**配置：** 修改脚本中的 `host` 和 `password` 参数

**依赖：** `requests`

---

### huawei_repeater_manager.py
华为路由器 TC7001 中继器管理工具。

```bash
# 查看设备信息
python huawei_repeater_manager.py --action info

# 扫描 WiFi
python huawei_repeater_manager.py --action scan

# 查看中继状态
python huawei_repeater_manager.py --action status

# 配置中继连接
python huawei_repeater_manager.py --action connect --ssid "WiFi名称" --wifi-password "密码"
```

**参数：**
- `--host`: 路由器 IP（默认 192.168.10.1）
- `--password`: 路由器密码

**依赖：** `requests`

---

### wifi_handshake_capture.sh
WiFi 握手包自动抓取脚本（用于安全测试）。

```bash
sudo ./wifi_handshake_capture.sh
```

**功能：**
- 自动检测并启用无线网卡监听模式
- 实时扫描周围 WiFi 网络
- 自动发送 deauth 包并捕获握手包
- 验证并保存握手包文件

**输出目录：** `./captures/`

**依赖：** `aircrack-ng` 套件（脚本会自动安装）


---

## 输入法工具

### scel_to_ibus.py
将搜狗细胞词库 (.scel) 转换并导入 ibus-libpinyin 用户词库。

```bash
python scel_to_ibus.py <词库.scel> [更多词库.scel ...]
```

**示例：**
```bash
python scel_to_ibus.py 网络流行新词.scel
python scel_to_ibus.py *.scel
```

**导入后需重启 ibus：**
```bash
ibus restart
```

**用户词库位置：** `~/.cache/ibus/libpinyin/table-user.db`

---

## 浏览器脚本

### 小红书下载视频.js
浏览器控制台脚本，用于批量获取小红书视频链接。

**使用方法：**
1. 打开小红书用户主页
2. 按 F12 打开开发者工具
3. 在 Console 中粘贴并执行脚本
4. 滚动页面加载更多视频
5. 执行 `downloadHref()` 下载链接列表
6. 执行 `downloadTitle()` 下载标题列表

**附带命令（合并下载的视频）：**
```bash
# MP4 转 TS
for f in *.mp4; do
    ffmpeg -i "$f" -c copy -bsf:v h264_mp4toannexb -f mpegts "${f%.mp4}.ts"
done

# 合并并转 MP3
cat *.ts > combined.ts
ffmpeg -i combined.ts -q:a 0 -map a output.mp3
```


