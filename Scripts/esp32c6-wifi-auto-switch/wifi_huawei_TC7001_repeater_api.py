#!/usr/bin/env python3
"""
华为路由器TC7001中继WiFi管理API
- 使用RSA-OAEP加密WiFi密码
- 支持纯API方式切换中继配置
"""

import requests
import hashlib
import hmac
import binascii
import os
import re
import time
import json
import base64

from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_OAEP
from Crypto.Hash import SHA1

# 已知WiFi密码配置
KNOWN_WIFI = {
    "CMCC-x4QR": "bdmc62781899",
    "TP000555": "19860311",
    "HL5G": "88888888qq",
    "柏柏": "bb888888",
}


class HuaweiRouterAPI:
    def __init__(self, host="192.168.10.1", password="@congzheng"):
        self.base_url = f"http://{host}"
        self.password = password
        self.session = requests.Session()
        self.csrf_param = None
        self.csrf_token = None
        self.enc_pubkey_n = None
        self.enc_pubkey_e = None
        
    def _get_csrf_tokens(self):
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
    
    def _get_headers(self, content_type='application/json;charset=UTF-8'):
        headers = {
            "Content-Type": content_type,
            "X-Requested-With": "XMLHttpRequest",
            "_ResponseFormat": "JSON",
            "Referer": f"{self.base_url}/html/index.html",
        }
        if self.csrf_param and self.csrf_token:
            headers[self.csrf_param] = self.csrf_token
        return headers
    
    def _wrap_data(self, data):
        return {
            "csrf": {"csrf_param": self.csrf_param, "csrf_token": self.csrf_token},
            "data": data
        }
    
    def _update_csrf(self, resp_json):
        if isinstance(resp_json, dict) and resp_json.get("csrf_param"):
            self.csrf_param = resp_json["csrf_param"]
            self.csrf_token = resp_json["csrf_token"]
            return True
        return False

    def _rsa_oaep_encrypt(self, plaintext):
        """使用RSA-OAEP加密，与路由器Vue.$util.enc兼容"""
        n = int(self.enc_pubkey_n, 16)
        e = int(self.enc_pubkey_e, 16)
        key = RSA.construct((n, e))
        cipher = PKCS1_OAEP.new(key, hashAlgo=SHA1)
        b64_input = base64.b64encode(plaintext.encode('utf-8')).decode('utf-8')
        chunk_size = 214
        result = ''
        for i in range(0, len(b64_input), chunk_size):
            chunk = b64_input[i:i+chunk_size]
            encrypted = cipher.encrypt(chunk.encode('utf-8'))
            result += encrypted.hex()
        return result

    def login(self):
        if not self._get_csrf_tokens():
            print("[!] 无法获取 CSRF tokens")
            return False
            
        first_nonce = self._generate_nonce()
        resp = self.session.post(
            f"{self.base_url}/api/system/user_login_nonce",
            json=self._wrap_data({"username": "admin", "firstnonce": first_nonce}),
            headers=self._get_headers()
        )
        
        nonce_resp = resp.json()
        self._update_csrf(nonce_resp)
        if nonce_resp.get("err") != 0:
            print("[!] 登录失败")
            return False
            
        salt = nonce_resp.get("salt", "")
        iterations = nonce_resp.get("iterations", 100)
        final_nonce = nonce_resp.get("servernonce", "")
        
        auth_msg = f"{first_nonce},{final_nonce},{final_nonce}"
        salted_password = hashlib.pbkdf2_hmac('sha256', self.password.encode('utf-8'), bytes.fromhex(salt), iterations, dklen=32)
        client_key = hmac.new(b"Client Key", salted_password, hashlib.sha256).digest()
        stored_key = hashlib.sha256(client_key).digest()
        client_signature = hmac.new(auth_msg.encode('utf-8'), stored_key, hashlib.sha256).digest()
        client_proof = bytes(x ^ y for x, y in zip(client_key, client_signature))
        
        resp = self.session.post(
            f"{self.base_url}/api/system/user_login_proof",
            json=self._wrap_data({"clientproof": client_proof.hex(), "finalnonce": final_nonce}),
            headers=self._get_headers()
        )
        
        proof_resp = resp.json()
        self._update_csrf(proof_resp)
        return proof_resp.get("err") == 0
    
    def get_enc_pubkey(self):
        resp = self.session.get(f"{self.base_url}/api/system/encpubkey", headers=self._get_headers())
        try:
            pubkey = resp.json()
            self.enc_pubkey_n = pubkey.get('EncpubkeyN')
            self.enc_pubkey_e = pubkey.get('EncpubkeyE')
        except:
            pass
    
    def scan_wifi(self, wait_time=10):
        resp = self.session.post(
            f"{self.base_url}/api/ntwk/wifiscan",
            json=self._wrap_data({"action": 1}),
            headers=self._get_headers()
        )
        try:
            self._update_csrf(resp.json())
        except:
            pass
        
        time.sleep(wait_time)
        
        resp = self.session.get(f"{self.base_url}/api/ntwk/wifiscanresult", headers=self._get_headers())
        try:
            networks = resp.json()
            if isinstance(networks, list):
                return networks
        except:
            pass
        return []
    
    def get_repeater_status(self):
        resp = self.session.get(f"{self.base_url}/api/ntwk/repeaterstate", headers=self._get_headers())
        try:
            return resp.json()
        except:
            return {}
    
    def set_repeater(self, target_net, wifi_password):
        """配置中继器连接"""
        ssid = target_net.get('WifiSsid', '')
        print(f"正在连接 {ssid} ...", end=" ", flush=True)
        
        self.get_enc_pubkey()
        enc_pwd = self._rsa_oaep_encrypt(wifi_password)
        
        dial_data = {
            'AddManuel': 0,
            'BSSID': target_net.get('BSSID', '').upper(),
            'Channel': target_net.get('Channel', 0),
            'EncryptionType': target_net.get('EncryptionType', ''),
            'WepEncyptionIndex': 1,
            'WepEncyptionMode': '',
            'WifiSsid': ssid,
            'WifiAuthMode': target_net.get('WifiAuthMode', ''),
            'wifiwisprpwd': enc_pwd,
            'WepKey': '',
        }
        
        payload = {
            'action': 'update',
            'data': dial_data,
            'csrf': {'csrf_param': self.csrf_param, 'csrf_token': self.csrf_token}
        }
        
        headers = {
            'Accept': 'application/json, text/javascript, */*; q=0.01',
            'Content-Type': 'application/json; charset=UTF-8;enp',
            'X-Requested-With': 'XMLHttpRequest',
            '_ResponseFormat': 'JSON',
            'Referer': f'{self.base_url}/html/index.html',
            self.csrf_param: self.csrf_token
        }
        
        resp = self.session.post(
            f'{self.base_url}/api/ntwk/RepeaterDial',
            data=json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8'),
            headers=headers
        )
        
        try:
            result = resp.json()
            self._update_csrf(result)
            if result.get('errcode') == 0:
                print("已连接！")
                time.sleep(3)
                return True
        except:
            pass
        print("失败")
        time.sleep(3)
        return False


def display_networks(networks, current_ssid):
    """显示已知WiFi列表"""
    known_nets = [net for net in networks if net.get('WifiSsid', '') in KNOWN_WIFI]
    sorted_nets = sorted(known_nets, key=lambda x: int(x.get('WifiSignal', 0)), reverse=True)
    
    print("可用 WiFi 列表 (按信号强度排序)")
    print("=" * 40)
    print(f"{'序号':<4} {'SSID':<20} {'信号':<8}")
    print("-" * 40)
    
    for i, net in enumerate(sorted_nets, 1):
        ssid = net.get('WifiSsid', 'N/A')
        signal = net.get('WifiSignal', 'N/A')
        mark = " *" if ssid == current_ssid else ""
        print(f"{i:<4} {ssid:<20} {signal}%{mark}")
    
    print("-" * 40)
    return sorted_nets


def main():
    import argparse
    parser = argparse.ArgumentParser(description='华为路由器中继WiFi选择器')
    parser.add_argument('--host', default='192.168.10.1', help='路由器IP')
    parser.add_argument('--password', default='@congzheng', help='管理密码')
    parser.add_argument('--manual', action='store_true', help='手动选择WiFi')
    parser.add_argument('--target', help='指定WiFi SSID')
    args = parser.parse_args()
    
    router = HuaweiRouterAPI(host=args.host, password=args.password)
    
    if not router.login():
        return
    
    status = router.get_repeater_status()
    current_ssid = status.get('ssid', '')
    print(f"当前连接: {current_ssid or '无'}")
    print("正在发现可用 WiFi ...", end="\r", flush=True)

    
    # 扫描WiFi
    sorted_nets = []
    found_ssids = set()
    additional_scans = 0
    max_additional_scans = 2
    
    for attempt in range(7):  # 最多7次：5次初始 + 2次额外
        networks = router.scan_wifi()
        known_nets = [net for net in networks if net.get('WifiSsid', '') in KNOWN_WIFI]
        current_ssids = {net.get('WifiSsid', '') for net in known_nets}
        
        # 检查是否有新的WiFi
        new_ssids = current_ssids - found_ssids
        if new_ssids:
            found_ssids.update(new_ssids)
            sorted_nets = display_networks(networks, current_ssid)
            print(f"[发现 {len(found_ssids)} 个已知WiFi]")
        
        # 如果找到至少2个，开始额外扫描计数
        if len(found_ssids) >= 2:
            if additional_scans < max_additional_scans:
                additional_scans += 1
                print(f"继续扫描中... ({additional_scans}/{max_additional_scans})", end="\r", flush=True)
            else:
                print(f"\n扫描完成，共发现 {len(found_ssids)} 个已知WiFi")
                break
    
    if not sorted_nets:
        print("[!] 未找到足够的已知WiFi")
        return
    
    # 选择目标
    if args.target:
        target = next((n for n in sorted_nets if n.get('WifiSsid') == args.target), None)
        if not target:
            print(f"[!] 未找到: {args.target}")
            return
    elif args.manual:
        while True:
            try:
                choice = input("\n请输入序号 (0退出): ").strip()
                if choice == '0':
                    return
                idx = int(choice) - 1
                if 0 <= idx < len(sorted_nets):
                    target = sorted_nets[idx]
                    break
            except ValueError:
                pass
    else:
        # 自动选择信号最强
        best = sorted_nets[0]
        if best.get('WifiSsid') == current_ssid:
            print(f"当前已是信号最强，无需切换")
            return
        target = best
    
    ssid = target.get('WifiSsid', '')
    if ssid == current_ssid:
        print("已连接该网络")
        return
    
    wifi_password = KNOWN_WIFI.get(ssid)
    if not wifi_password:
        print("[!] 未知密码")
        return
    
    router.set_repeater(target, wifi_password)


if __name__ == "__main__":
    main()
