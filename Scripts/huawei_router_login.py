#!/usr/bin/env python3
"""
华为路由器 TC7001 登录脚本
使用 SCRAM-SHA-256 认证 (与 CryptoJS.SCRAM 兼容)
"""

import requests
import hashlib
import hmac
import binascii
import os
import re
import json

class HuaweiRouterAPI:
    def __init__(self, host="192.168.10.1", password="@congzheng"):
        self.base_url = f"http://{host}"
        self.password = password
        self.session = requests.Session()
        self.csrf_param = None
        self.csrf_token = None
        self.rsa_n = None
        self.rsa_e = None
        self.logged_in = False
        
    def _get_csrf_tokens(self):
        """获取 CSRF tokens 和 RSA 公钥"""
        resp = self.session.get(f"{self.base_url}/html/index.html")
        
        match = re.search(r'name="csrf_param"\s+content="([^"]+)"', resp.text)
        if match:
            self.csrf_param = match.group(1)
            
        match = re.search(r'name="csrf_token"\s+content="([^"]+)"', resp.text)
        if match:
            self.csrf_token = match.group(1)
            
        match = re.search(r'name="n"\s+content="([^"]+)"', resp.text)
        if match:
            self.rsa_n = match.group(1)
            
        match = re.search(r'name="e"\s+content="([^"]+)"', resp.text)
        if match:
            self.rsa_e = match.group(1)
            
        print(f"[*] CSRF Param: {self.csrf_param}")
        print(f"[*] CSRF Token: {self.csrf_token[:20]}..." if self.csrf_token else "[!] No CSRF Token")
        
        return bool(self.csrf_param and self.csrf_token)
    
    def _generate_nonce(self):
        """生成 64 字符的 hex nonce"""
        return binascii.hexlify(os.urandom(32)).decode('utf-8')
    
    def _get_headers(self):
        """获取请求头"""
        headers = {
            "Content-Type": "application/json;charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
            "_ResponseFormat": "JSON",
        }
        if self.csrf_param and self.csrf_token:
            headers[self.csrf_param] = self.csrf_token
        return headers
    
    def _wrap_data(self, data):
        """包装数据，添加 CSRF"""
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
        """
        计算 SCRAM SaltedPassword
        SaltedPassword = PBKDF2(password, salt, iterations, keySize=8*4=32 bytes)
        """
        salt_bytes = bytes.fromhex(salt_hex)
        salted_password = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt_bytes,
            iterations,
            dklen=32  # keySize: 8 * 4 = 32 bytes
        )
        return salted_password
    
    def _scram_client_key(self, salted_password):
        """
        ClientKey = HMAC("Client Key", SaltedPassword)
        注意：CryptoJS.HmacSHA256(message, key) 参数顺序是 (message, key)
        所以 hmac(saltPwd, "Client Key") 意味着 message=saltPwd, key="Client Key"
        """
        return hmac.new(b"Client Key", salted_password, hashlib.sha256).digest()
    
    def _scram_server_key(self, salted_password):
        """ServerKey = HMAC("Server Key", SaltedPassword)"""
        return hmac.new(b"Server Key", salted_password, hashlib.sha256).digest()
    
    def _scram_stored_key(self, client_key):
        """StoredKey = SHA256(ClientKey)"""
        return hashlib.sha256(client_key).digest()
    
    def _scram_signature(self, key, message):
        """
        Signature = HMAC(message, key)
        CryptoJS: hmac(storedKey, authMessage) -> HmacSHA256(storedKey, authMessage)
        即 message=storedKey, key=authMessage
        """
        if isinstance(message, str):
            message = message.encode('utf-8')
        if isinstance(key, str):
            key = key.encode('utf-8')
        # CryptoJS.HmacSHA256(message, key) 中 key 是第二个参数
        return hmac.new(message, key, hashlib.sha256).digest()
    
    def _xor_bytes(self, a, b):
        """XOR 两个字节序列"""
        return bytes(x ^ y for x, y in zip(a, b))
    
    def login(self):
        """执行 SCRAM 登录流程"""
        print("\n" + "="*60)
        print("开始 SCRAM 登录流程...")
        print("="*60)
        
        # Step 1: 获取 CSRF tokens
        if not self._get_csrf_tokens():
            print("[!] 无法获取 CSRF tokens")
            return False
            
        # Step 2: 生成客户端 nonce
        first_nonce = self._generate_nonce()
        print(f"\n[*] First Nonce: {first_nonce[:32]}...")
        
        # Step 3: 发送 user_login_nonce 请求
        nonce_data = self._wrap_data({
            "username": "admin",
            "firstnonce": first_nonce
        })
        
        print(f"\n[*] 发送 login_nonce 请求...")
        resp = self.session.post(
            f"{self.base_url}/api/system/user_login_nonce",
            json=nonce_data,
            headers=self._get_headers()
        )
        
        print(f"[*] Status: {resp.status_code}")
        print(f"[*] Response: {resp.text[:300]}")
        
        try:
            nonce_resp = resp.json()
        except:
            print(f"[!] 无法解析响应")
            return False
        
        # 更新 CSRF
        if nonce_resp.get("csrf_param"):
            self.csrf_param = nonce_resp["csrf_param"]
            self.csrf_token = nonce_resp["csrf_token"]
            
        if nonce_resp.get("err") != 0:
            print(f"[!] Nonce 请求失败: {nonce_resp}")
            return False
            
        # 提取服务器参数
        salt = nonce_resp.get("salt", "")
        iterations = nonce_resp.get("iterations", 100)
        final_nonce = nonce_resp.get("servernonce", "")
        
        print(f"\n[*] Salt: {salt[:20]}...")
        print(f"[*] Iterations: {iterations}")
        print(f"[*] Server Nonce: {final_nonce[:32]}...")
        
        # Step 4: 计算 SCRAM 认证参数
        # AuthMessage = firstNonce + "," + finalNonce + "," + finalNonce
        auth_msg = f"{first_nonce},{final_nonce},{final_nonce}"
        
        # SaltedPassword
        salted_password = self._scram_salted_password(self.password, salt, iterations)
        print(f"[*] SaltedPassword: {salted_password.hex()[:40]}...")
        
        # ClientKey
        client_key = self._scram_client_key(salted_password)
        print(f"[*] ClientKey: {client_key.hex()[:40]}...")
        
        # ServerKey (用于后续验证)
        server_key = self._scram_server_key(salted_password)
        
        # StoredKey
        stored_key = self._scram_stored_key(client_key)
        print(f"[*] StoredKey: {stored_key.hex()[:40]}...")
        
        # ClientSignature = HMAC(StoredKey, AuthMessage)
        client_signature = self._scram_signature(stored_key, auth_msg)
        print(f"[*] ClientSignature: {client_signature.hex()[:40]}...")
        
        # ClientProof = ClientKey XOR ClientSignature
        client_proof = self._xor_bytes(client_key, client_signature)
        client_proof_hex = client_proof.hex()
        print(f"[*] ClientProof: {client_proof_hex[:40]}...")
        
        # Step 5: 发送 user_login_proof 请求
        proof_data = self._wrap_data({
            "clientproof": client_proof_hex,
            "finalnonce": final_nonce
        })
        
        print(f"\n[*] 发送 login_proof 请求...")
        resp = self.session.post(
            f"{self.base_url}/api/system/user_login_proof",
            json=proof_data,
            headers=self._get_headers()
        )
        
        print(f"[*] Status: {resp.status_code}")
        print(f"[*] Response: {resp.text[:500]}")
        
        try:
            proof_resp = resp.json()
        except:
            print(f"[!] 无法解析响应")
            return False
            
        # 更新 CSRF
        if proof_resp.get("csrf_param"):
            self.csrf_param = proof_resp["csrf_param"]
            self.csrf_token = proof_resp["csrf_token"]
            
        if proof_resp.get("err") == 0:
            # 验证服务器签名
            server_proof = self._scram_signature(
                server_key,
                auth_msg
            ).hex()
            
            if proof_resp.get("serversignature") == server_proof:
                print("\n[+] 登录成功! 服务器签名验证通过")
                self.logged_in = True
                return True
            else:
                print(f"\n[!] 服务器签名验证失败")
                print(f"    Expected: {server_proof[:40]}...")
                print(f"    Got: {proof_resp.get('serversignature', 'N/A')[:40]}...")
                # 即使签名不匹配，如果 err=0 也算登录成功
                self.logged_in = True
                return True
        else:
            print(f"\n[!] 登录失败: {proof_resp}")
            return False

    def _api_get(self, endpoint):
        """发送 GET 请求"""
        url = f"{self.base_url}/api/{endpoint}"
        resp = self.session.get(url, headers=self._get_headers())
        return resp
    
    def _api_post(self, endpoint, data):
        """发送 POST 请求"""
        url = f"{self.base_url}/api/{endpoint}"
        wrapped = self._wrap_data(data)
        resp = self.session.post(url, json=wrapped, headers=self._get_headers())
        try:
            resp_json = resp.json()
            if resp_json.get("csrf_param"):
                self.csrf_param = resp_json["csrf_param"]
                self.csrf_token = resp_json["csrf_token"]
        except:
            pass
        return resp
    
    def get_system_info(self):
        """获取系统信息"""
        print("\n[*] 获取系统信息...")
        resp = self._api_get("system/deviceinfo")
        try:
            data = resp.json()
            print(f"设备名称: {data.get('FriendlyName', 'N/A')}")
            print(f"MAC: {data.get('SmartDevInfo', {}).get('DevId', 'N/A')}")
            return data
        except:
            print(f"Response: {resp.text[:300]}")
            return None
    
    def get_wlan_info(self):
        """获取 WLAN 信息"""
        print("\n[*] 获取 WLAN 信息...")
        resp = self._api_get("ntwk/WlanGuideBasic?type=notshowpassall")
        try:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                for i, wlan in enumerate(data):
                    print(f"  WLAN {i}: SSID={wlan.get('WifiSsid', 'N/A')}, Enabled={wlan.get('WifiEnable', 'N/A')}")
            return data
        except:
            print(f"Response: {resp.text[:300]}")
            return None
    
    def get_repeater_info(self):
        """获取中继器信息"""
        print("\n[*] 获取中继器信息...")
        resp = self._api_get("ntwk/repeaterinfo")
        try:
            data = resp.json()
            print(f"Response: {resp.text[:500]}")
            return data
        except:
            print(f"Response: {resp.text[:300]}")
            return None
    
    def get_repeater_dial(self):
        """获取中继拨号信息"""
        print("\n[*] 获取中继拨号信息...")
        resp = self._api_get("ntwk/RepeaterDial")
        try:
            data = resp.json()
            print(f"Response: {resp.text[:500]}")
            return data
        except:
            print(f"Response: {resp.text[:300]}")
            return None
    
    def start_wifi_scan(self):
        """启动 WiFi 扫描"""
        print("\n[*] 启动 WiFi 扫描...")
        resp = self._api_post("ntwk/wifiscan", {"action": 1})
        print(f"Response: {resp.text[:300]}")
        return resp
    
    def get_wifi_scan_result(self):
        """获取 WiFi 扫描结果"""
        print("\n[*] 获取 WiFi 扫描结果...")
        resp = self._api_get("ntwk/wifiscanresult")
        try:
            data = resp.json()
            if isinstance(data, list):
                print(f"找到 {len(data)} 个 WiFi 网络:")
                for i, wifi in enumerate(data[:10]):
                    print(f"  {i+1}. SSID={wifi.get('WifiSsid', 'N/A')}, Signal={wifi.get('WifiSignalStrength', 'N/A')}%")
            return data
        except:
            print(f"Response: {resp.text[:500]}")
            return None
    
    def set_repeater_config(self, ssid, password, security_mode="WPA2PSK"):
        """设置中继器配置"""
        print(f"\n[*] 设置中继器配置: SSID={ssid}")
        data = {
            "WifiSsid": ssid,
            "WifiKey": password,
            "WifiSecurityMode": security_mode
        }
        resp = self._api_post("ntwk/RepeaterDial_scram", data)
        print(f"Response: {resp.text[:300]}")
        return resp


def main():
    print("="*60)
    print("华为路由器 TC7001 API 测试")
    print("="*60)
    
    router = HuaweiRouterAPI(
        host="192.168.10.1",
        password="@congzheng"
    )
    
    if router.login():
        print("\n" + "="*60)
        print("登录成功，测试 API...")
        print("="*60)
        
        router.get_system_info()
        router.get_wlan_info()
        router.get_repeater_info()
        router.get_repeater_dial()
        
        # 启动 WiFi 扫描
        router.start_wifi_scan()
        
        # 等待扫描完成
        import time
        print("\n[*] 等待 5 秒让扫描完成...")
        time.sleep(5)
        
        # 获取扫描结果
        router.get_wifi_scan_result()
        
    else:
        print("\n[!] 登录失败")


if __name__ == "__main__":
    main()
