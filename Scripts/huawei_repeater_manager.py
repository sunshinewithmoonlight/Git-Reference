#!/usr/bin/env python3
"""
华为路由器 TC7001 中继器管理脚本
支持：登录、扫描WiFi、配置中继
"""

import requests
import hashlib
import hmac
import binascii
import os
import re
import json
import time
import argparse

class HuaweiRouterAPI:
    def __init__(self, host="192.168.10.1", password="@congzheng"):
        self.base_url = f"http://{host}"
        self.password = password
        self.session = requests.Session()
        self.csrf_param = None
        self.csrf_token = None
        self.logged_in = False
        
    def _get_csrf_tokens(self):
        """获取 CSRF tokens"""
        resp = self.session.get(f"{self.base_url}/html/index.html")
        match = re.search(r'name="csrf_param"\s+content="([^"]+)"', resp.text)
        if match:
            self.csrf_param = match.group(1)
        match = re.search(r'name="csrf_token"\s+content="([^"]+)"', resp.text)
        if match:
            self.csrf_token = match.group(1)
        return bool(self.csrf_param and self.csrf_token)
    
    def _generate_nonce(self):
        return binascii.hexlify(os.urandom(32)).decode('utf-8')
    
    def _get_headers(self):
        headers = {
            "Content-Type": "application/json;charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
            "_ResponseFormat": "JSON",
        }
        if self.csrf_param and self.csrf_token:
            headers[self.csrf_param] = self.csrf_token
        return headers
    
    def _wrap_data(self, data):
        wrapped = {
            "csrf": {
                "csrf_param": self.csrf_param,
                "csrf_token": self.csrf_token
            }
        }
        if data:
            wrapped["data"] = data
        return wrapped
    
    def _scram_salted_password(self, password, salt_hex, iterations):
        salt_bytes = bytes.fromhex(salt_hex)
        return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt_bytes, iterations, dklen=32)
    
    def _scram_client_key(self, salted_password):
        return hmac.new(b"Client Key", salted_password, hashlib.sha256).digest()
    
    def _scram_server_key(self, salted_password):
        return hmac.new(b"Server Key", salted_password, hashlib.sha256).digest()
    
    def _scram_stored_key(self, client_key):
        return hashlib.sha256(client_key).digest()
    
    def _scram_signature(self, key, message):
        if isinstance(message, str):
            message = message.encode('utf-8')
        if isinstance(key, str):
            key = key.encode('utf-8')
        return hmac.new(message, key, hashlib.sha256).digest()
    
    def _xor_bytes(self, a, b):
        return bytes(x ^ y for x, y in zip(a, b))
    
    def _update_csrf(self, resp_json):
        if resp_json.get("csrf_param"):
            self.csrf_param = resp_json["csrf_param"]
            self.csrf_token = resp_json["csrf_token"]

    def login(self, verbose=True):
        """执行 SCRAM 登录"""
        if verbose:
            print("[*] 正在登录...")
        
        if not self._get_csrf_tokens():
            print("[!] 无法获取 CSRF tokens")
            return False
            
        first_nonce = self._generate_nonce()
        
        nonce_data = self._wrap_data({
            "username": "admin",
            "firstnonce": first_nonce
        })
        
        resp = self.session.post(
            f"{self.base_url}/api/system/user_login_nonce",
            json=nonce_data,
            headers=self._get_headers()
        )
        
        try:
            nonce_resp = resp.json()
        except:
            print("[!] 无法解析响应")
            return False
        
        self._update_csrf(nonce_resp)
            
        if nonce_resp.get("err") != 0:
            print(f"[!] Nonce 请求失败")
            return False
            
        salt = nonce_resp.get("salt", "")
        iterations = nonce_resp.get("iterations", 100)
        final_nonce = nonce_resp.get("servernonce", "")
        
        auth_msg = f"{first_nonce},{final_nonce},{final_nonce}"
        salted_password = self._scram_salted_password(self.password, salt, iterations)
        client_key = self._scram_client_key(salted_password)
        stored_key = self._scram_stored_key(client_key)
        client_signature = self._scram_signature(stored_key, auth_msg)
        client_proof = self._xor_bytes(client_key, client_signature)
        
        proof_data = self._wrap_data({
            "clientproof": client_proof.hex(),
            "finalnonce": final_nonce
        })
        
        resp = self.session.post(
            f"{self.base_url}/api/system/user_login_proof",
            json=proof_data,
            headers=self._get_headers()
        )
        
        try:
            proof_resp = resp.json()
        except:
            print("[!] 无法解析响应")
            return False
            
        self._update_csrf(proof_resp)
            
        if proof_resp.get("err") == 0:
            if verbose:
                print("[+] 登录成功!")
            self.logged_in = True
            return True
        else:
            print(f"[!] 登录失败: {proof_resp.get('errorCategory', 'unknown')}")
            return False
    
    def _api_get(self, endpoint):
        url = f"{self.base_url}/api/{endpoint}"
        resp = self.session.get(url, headers=self._get_headers())
        try:
            self._update_csrf(resp.json())
        except:
            pass
        return resp
    
    def _api_post(self, endpoint, data):
        url = f"{self.base_url}/api/{endpoint}"
        wrapped = self._wrap_data(data)
        resp = self.session.post(url, json=wrapped, headers=self._get_headers())
        try:
            self._update_csrf(resp.json())
        except:
            pass
        return resp
    
    def get_device_info(self):
        """获取设备信息"""
        resp = self._api_get("system/deviceinfo")
        try:
            data = resp.json()
            return {
                "name": data.get("FriendlyName", "N/A"),
                "model": data.get("custinfo", {}).get("CustDeviceName", "N/A"),
                "mac": data.get("SmartDevInfo", {}).get("DevId", "N/A"),
                "uptime": data.get("UpTime", 0)
            }
        except:
            return None
    
    def get_repeater_status(self):
        """获取中继器状态"""
        resp = self._api_get("ntwk/repeaterinfo")
        try:
            return resp.json()
        except:
            return None
    
    def scan_wifi(self, wait_time=5):
        """扫描周围的 WiFi 网络"""
        print("[*] 启动 WiFi 扫描...")
        self._api_post("ntwk/wifiscan", {"action": 1})
        
        print(f"[*] 等待 {wait_time} 秒...")
        time.sleep(wait_time)
        
        resp = self._api_get("ntwk/wifiscanresult")
        try:
            networks = resp.json()
            if isinstance(networks, list):
                return networks
        except:
            pass
        return []
    
    def get_current_repeater_config(self):
        """获取当前中继配置"""
        resp = self._api_get("ntwk/RepeaterDial")
        try:
            return resp.json()
        except:
            return None
    
    def set_repeater_config(self, ssid, password, security_mode="WPA2PSK", band="2.4G"):
        """设置中继器配置"""
        print(f"[*] 配置中继器连接到: {ssid}")
        
        data = {
            "WifiSsid": ssid,
            "WifiKey": password,
            "WifiSecurityMode": security_mode
        }
        
        resp = self._api_post("ntwk/RepeaterDial_scram", data)
        try:
            result = resp.json()
            if result.get("errcode") == 0 or result.get("err") == 0:
                print("[+] 配置成功!")
                return True
            else:
                print(f"[!] 配置失败: {result}")
                return False
        except:
            print(f"[!] 响应解析失败: {resp.text[:200]}")
            return False


def main():
    parser = argparse.ArgumentParser(description='华为路由器 TC7001 中继器管理')
    parser.add_argument('--host', default='192.168.10.1', help='路由器 IP 地址')
    parser.add_argument('--password', default='@congzheng', help='路由器密码')
    parser.add_argument('--action', choices=['info', 'scan', 'status', 'connect'], 
                        default='info', help='执行的操作')
    parser.add_argument('--ssid', help='要连接的 WiFi SSID')
    parser.add_argument('--wifi-password', help='WiFi 密码')
    
    args = parser.parse_args()
    
    router = HuaweiRouterAPI(host=args.host, password=args.password)
    
    if not router.login():
        return
    
    if args.action == 'info':
        print("\n" + "="*50)
        print("设备信息")
        print("="*50)
        info = router.get_device_info()
        if info:
            print(f"设备名称: {info['name']}")
            print(f"型号: {info['model']}")
            print(f"MAC: {info['mac']}")
            print(f"运行时间: {info['uptime']} 秒")
    
    elif args.action == 'status':
        print("\n" + "="*50)
        print("中继器状态")
        print("="*50)
        status = router.get_repeater_status()
        if status:
            print(f"中继启用: {status.get('RepeaterEnable', 'N/A')}")
            print(f"WLAN 模式: {status.get('WLANMode', 'N/A')}")
        
        config = router.get_current_repeater_config()
        if config:
            print(f"当前配置: {json.dumps(config, indent=2, ensure_ascii=False)}")
    
    elif args.action == 'scan':
        print("\n" + "="*50)
        print("WiFi 扫描结果")
        print("="*50)
        networks = router.scan_wifi()
        if networks:
            print(f"\n找到 {len(networks)} 个网络:\n")
            for i, net in enumerate(networks, 1):
                ssid = net.get('WifiSsid', 'N/A')
                signal = net.get('WifiSignal', 'N/A')
                security = net.get('WifiSecMode', net.get('WifiAuthMode', 'N/A'))
                channel = net.get('Channel', 'N/A')
                bssid = net.get('BSSID', 'N/A')
                connected = "✓" if net.get('isConnect') else ""
                print(f"{i:2}. {ssid} {connected}")
                print(f"    信号: {signal}%, 频道: {channel}, 加密: {security}")
                print(f"    BSSID: {bssid}")
                print()
        else:
            print("未找到 WiFi 网络")
    
    elif args.action == 'connect':
        if not args.ssid or not args.wifi_password:
            print("[!] 请提供 --ssid 和 --wifi-password 参数")
            return
        
        print("\n" + "="*50)
        print("配置中继连接")
        print("="*50)
        router.set_repeater_config(args.ssid, args.wifi_password)


if __name__ == "__main__":
    main()
