"""schemas.py 里三个用户相关类的验收：不启动服务，直接调 Pydantic。"""

from pydantic import ValidationError

import schemas


def expect_ok(label, cls, payload):
    try:
        obj = cls(**payload)
        print(f"[通过] {label}")
        return obj
    except ValidationError as e:
        first = e.errors()[0]
        print(f"[!] {label} 本该通过却被拒: {first['loc']} {first['msg']}")
        return None


def expect_reject(label, cls, payload):
    try:
        cls(**payload)
        print(f"[!] {label} 本该被拒却通过了")
    except ValidationError as e:
        first = e.errors()[0]
        loc = ".".join(str(x) for x in first["loc"])
        print(f"[通过] {label} 被拒 -> {loc}: {first['msg']}")


print("=== 1. UserRegister 的边界 ===")
u = expect_ok("username=alice, password=secret123",
              schemas.UserRegister, {"username": "alice", "password": "secret123"})
expect_reject("username 只有 2 位", schemas.UserRegister, {"username": "ab", "password": "secret123"})
expect_reject("username 21 位", schemas.UserRegister, {"username": "a" * 21, "password": "secret123"})
expect_reject("password 只有 5 位", schemas.UserRegister, {"username": "alice", "password": "12345"})
expect_reject("少传 password", schemas.UserRegister, {"username": "alice"})

u2 = expect_ok("多塞一个 id（Pydantic 默认静默丢弃）", schemas.UserRegister,
               {"username": "alice", "password": "secret123", "id": 1})
if u2 is not None:
    print(f"       -> 实际字段: {list(u2.model_dump())}，id 被丢掉了")

print("\n=== 2. UserResponse 的字段清单 ===")
print("字段:", list(schemas.UserResponse.model_fields))
print("含 hashed_password:", "hashed_password" in schemas.UserResponse.model_fields)

print("\n=== 3. UserResponse 能不能吃 ORM 对象 ===")
print("from_attributes:", schemas.UserResponse.model_config.get("from_attributes"))

print("\n=== 4. Token 的默认值 ===")
t = schemas.Token(access_token="fake.jwt.here")
print("模型:", t.model_dump())
print("token_type 是小写:", t.token_type == "bearer")
