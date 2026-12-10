"""routers/auth.py 里三个工具函数的验收：不启服务，直接调。"""

import os
from datetime import datetime, timezone

import jwt
from dotenv import load_dotenv

from routers.auth import create_access_token, hash_password, verify_password

load_dotenv()

print("=== 1. hash_password：盐是随机的 ===")
h1 = hash_password("secret123")
h2 = hash_password("secret123")
print("  第 1 次:", h1)
print("  第 2 次:", h2)
print("  同一密码两次结果不同:", h1 != h2)
print("  都是 60 个字符:", len(h1) == 60 and len(h2) == 60)
print("  前 22 位的盐不同:", h1[7:29] != h2[7:29])

print("\n=== 2. verify_password：盐不同也都能过 ===")
print("  正确密码 vs 哈希1:", verify_password("secret123", h1))
print("  正确密码 vs 哈希2:", verify_password("secret123", h2))
print("  错一个字符 vs 哈希1:", verify_password("secret124", h1))

print("\n=== 3. create_access_token：payload 里有什么 ===")
token = create_access_token(42)
print("  token:", token[:50] + "..." if len(token) > 50 else token)
payload = jwt.decode(token, os.getenv("JWT_SECRET"), algorithms=["HS256"])
print("  解出来:", payload)
print("  sub 是字符串:", isinstance(payload["sub"], str), repr(payload["sub"]))
left = (payload["exp"] - datetime.now(timezone.utc).timestamp()) / 3600
print(f"  剩余有效期: {left:.1f} 小时")

print("\n=== 4. 过期时间能被识别 ===")
expired = jwt.encode(
    {"sub": "42", "exp": datetime.now(timezone.utc)},
    os.getenv("JWT_SECRET"),
    algorithm="HS256",
)
try:
    jwt.decode(expired, os.getenv("JWT_SECRET"), algorithms=["HS256"])
    print("  [!] 过期 token 居然解开了")
except jwt.ExpiredSignatureError:
    print("  过期 token 被拒: ExpiredSignatureError")

print("\n=== 5. 密钥不对就解不开 ===")
try:
    jwt.decode(token, "wrong-secret", algorithms=["HS256"])
    print("  [!] 用错密钥居然解开了")
except jwt.InvalidSignatureError:
    print("  错密钥被拒: InvalidSignatureError")
