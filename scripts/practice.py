"""Day 1 自测：python practice.py

8 项全 PASS 就说明类型注解、Pydantic 两关过了，可以继续往下学。
每段前面的注释就是"要理解的结论"，跑完对着看。
"""

import sys

from pydantic import BaseModel, Field, ValidationError
from typing import Literal

passed = 0
failed = 0


def check(name: str, ok: bool) -> None:
    global passed, failed
    if ok:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}")


class PuzzleRequest(BaseModel):
    word: str = Field(min_length=1, max_length=10)
    difficulty: Literal["easy", "normal", "hard"] = "easy"
    hint_count: int = Field(default=1, ge=0, le=3)


print("--- 1. 类型注解 ---")


def build_puzzle(word: str, difficulty: str = "easy") -> dict[str, str]:
    return {"word": word, "difficulty": difficulty}


result = build_puzzle(123, 456)
check("注解不拦运行时的错误类型（传 int 也照跑）", result == {"word": 123, "difficulty": 456})

print("--- 2. Pydantic 宽松转换 ---")

req = PuzzleRequest(word="梦", hint_count="2")
check('字符串 "2" 被转成整数', req.hint_count == 2 and isinstance(req.hint_count, int))

print("--- 3. Pydantic 拦截越界 ---")

try:
    PuzzleRequest(word="梦", difficulty="extreme")
    check("difficulty 越界应报错", False)
except ValidationError:
    check("difficulty 越界报错", True)

try:
    PuzzleRequest(hint_count=1)
    check("缺必填字段 word 应报错", False)
except ValidationError as exc:
    check("缺必填字段 word 报错", "word" in str(exc))

try:
    PuzzleRequest(word="梦" * 11)
    check("word 超长应报错", False)
except ValidationError:
    check("word 超过 10 字报错", True)

print("--- 4. 模型与 dict ---")

data = PuzzleRequest(word="梦").model_dump() #把它转换成普通字典
check("model_dump() 得到 dict", isinstance(data, dict) and data["word"] == "梦")

partial = PuzzleRequest(word="梦").model_dump(exclude_unset=True) #默认 dump      : {'word': '梦', 'difficulty': 'easy', 'hint_count': 1, 'answer': None}  exclude_unset  : {'word': '梦'}
check("exclude_unset 只留用户真传的字段", "hint_count" not in partial)

print()
print(f"结果：{passed} PASS / {failed} FAIL")
sys.exit(0 if failed == 0 else 1)
