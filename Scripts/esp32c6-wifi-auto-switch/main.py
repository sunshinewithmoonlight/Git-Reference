"""
ESP32-C6 WiFi自动切换主程序
启动时自动运行WiFi切换功能
"""

print('\n' + '='*50)
print('ESP32-C6 WiFi Auto Switch')
print('='*50 + '\n')

try:
    from wifi_auto_switch_v2 import main
    main()
except Exception as e:
    print(f'程序错误: {e}')
    import sys
    sys.print_exception(e)

print('\n程序结束')
