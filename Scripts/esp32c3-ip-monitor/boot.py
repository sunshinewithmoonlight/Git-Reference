import network
import time

SSID = "ShiningPort"
PASSWORD = "@congzheng"

def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    
    if wlan.isconnected():
        print("Already connected")
        print("IP:", wlan.ifconfig()[0])
        return wlan
    
    print("Connecting to", SSID)
    wlan.connect(SSID, PASSWORD)
    
    for _ in range(20):  # 最多等待20秒
        if wlan.isconnected():
            print("Connected!")
            print("IP:", wlan.ifconfig()[0])
            return wlan
        time.sleep(1)
        print(".", end="")
    
    print("\nFailed to connect")
    return None

connect_wifi()
