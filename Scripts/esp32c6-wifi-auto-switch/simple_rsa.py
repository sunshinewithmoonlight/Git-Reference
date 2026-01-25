"""
简化的RSA-OAEP实现（仅用于加密）
"""
import uhashlib
import ubinascii
import os

def i2osp(x, x_len):
    """整数转字节串（大端序）"""
    return x.to_bytes(x_len, 'big')

def os2ip(x):
    """字节串转整数（大端序）"""
    return int.from_bytes(x, 'big')

def mgf1(seed, length):
    """MGF1掩码生成函数（使用SHA1）"""
    hlen = 20  # SHA1输出长度
    output = b''
    counter = 0
    while len(output) < length:
        c = i2osp(counter, 4)
        output += uhashlib.sha1(seed + c).digest()
        counter += 1
    return output[:length]

def bit_length(n):
    """计算整数的位长度"""
    if n == 0:
        return 0
    return len(bin(n)) - 2  # bin()返回'0b...'，减去'0b'

def rsa_oaep_encrypt_simple(message, n, e):
    """
    简化的RSA-OAEP加密
    message: 要加密的消息（bytes）
    n: RSA模数（int）
    e: RSA公钥指数（int）
    """
    # 参数
    k = (bit_length(n) + 7) // 8  # 模数字节长度
    hlen = 20  # SHA1输出长度
    
    # 检查消息长度
    m_len = len(message)
    if m_len > k - 2 * hlen - 2:
        raise ValueError("Message too long")
    
    # OAEP编码
    # lHash = SHA1("")
    lhash = uhashlib.sha1(b'').digest()
    
    # PS = 零填充
    ps_len = k - m_len - 2 * hlen - 2
    ps = b'\x00' * ps_len
    
    # DB = lHash || PS || 0x01 || M
    db = lhash + ps + b'\x01' + message
    
    # seed = 随机20字节
    seed = os.urandom(hlen)
    
    # dbMask = MGF1(seed, k - hlen - 1)
    db_mask = mgf1(seed, k - hlen - 1)
    
    # maskedDB = DB xor dbMask
    masked_db = bytes(x ^ y for x, y in zip(db, db_mask))
    
    # seedMask = MGF1(maskedDB, hlen)
    seed_mask = mgf1(masked_db, hlen)
    
    # maskedSeed = seed xor seedMask
    masked_seed = bytes(x ^ y for x, y in zip(seed, seed_mask))
    
    # EM = 0x00 || maskedSeed || maskedDB
    em = b'\x00' + masked_seed + masked_db
    
    # RSA加密
    m = os2ip(em)
    c = pow(m, e, n)
    
    # 转回字节
    return i2osp(c, k)

def encrypt_password_like_pc(password, n, e):
    """
    按照PC版本的方式加密密码
    1. base64编码密码
    2. 分块（每块214字节）
    3. RSA-OAEP加密每块
    4. 拼接hex结果
    """
    # 1. base64编码
    b64_input = ubinascii.b2a_base64(password.encode('utf-8')).decode('utf-8').strip()
    
    # 2. 分块加密
    chunk_size = 214
    result = ''
    
    for i in range(0, len(b64_input), chunk_size):
        chunk = b64_input[i:i+chunk_size]
        encrypted = rsa_oaep_encrypt_simple(chunk.encode('utf-8'), n, e)
        result += ubinascii.hexlify(encrypted).decode()
    
    return result

def test_rsa():
    """测试RSA加密"""
    # 测试公钥（从路由器获取的）
    n_hex = 'c82f539348a4b9f7d05bb3916d9cba3323d4909748623adba3400b4bba5922681f33ad2200efa043b12e79162c147998d736e61368aba38704d99d53b0c12ad38fa7ed85786baeab253653bd85deaa54128ba56805db791ce6740e98664bc85e1dbc552814512e51b1e3dfb6c874721eb3850e240445b619c3f232193e38dd7c7ef0b0fd3417aa59fef583286a8a9e6482b0877ffedda5630e901623a10edd7bcd45d2326dba3905d163dce8a2433d48f9b27585f186e1c100cfd02033abdf2027d673467332ece4df4ff2fb958c18d6eeba882c82b8567f67c10cd063a52fe1f60504eabb50cb0a1c5e6a1c754a9c5cadba5ff15a3688b6c6999359313bad75'
    e_hex = '010001'
    
    n = int(n_hex, 16)
    e = int(e_hex, 16)
    
    # 测试WiFi密码
    password = "19860311"
    
    print(f"密码: {password}")
    
    try:
        encrypted_hex = encrypt_password_like_pc(password, n, e)
        print(f"加密成功!")
        print(f"加密结果长度: {len(encrypted_hex)} 字符")
        print(f"加密结果: {encrypted_hex[:100]}...")
    except Exception as e:
        print(f"加密失败: {e}")
        import sys
        sys.print_exception(e)

if __name__ == "__main__":
    test_rsa()
