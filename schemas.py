"""数据模型：定义"请求长什么样"和"响应长什么样"。

Pydantic 的作用：把校验规则写进类型里，FastAPI 读这些规则自动校验、自动生成 /docs。
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict,Field


class PuzzleRequest(BaseModel):
    """POST /puzzles 的请求体。前端少传、传错类型，都会被拦在进入函数之前。"""

    word: str = Field(min_length=1, max_length=10, description="谜底汉字")
    difficulty: Literal["easy", "normal", "hard"] = Field(
        default="easy", description="难度，只能是 easy / normal / hard"
    )
    hint_count: int = Field(default=1, ge=0, le=3, description="提示条数，0-3")
    answer: str | None = Field(default=None, description="可选：自定义提示语")
    hint: str | None = Field(default=None, max_length=50, description="一句提示语")


class PuzzleResponse(BaseModel):
    """返回给前端的形状。response_model 用它过滤字段，多余的绝不外泄。"""
    model_config = ConfigDict(from_attributes=True)
    id: int
    word: str
    difficulty: str
    answer: str | None = None
    hint_count: int = 1
    hint: str | None = None
    created_at: str


class FavoriteRequest(BaseModel):
    """收藏一条谜题时提交的数据"""
    puzzle_id: int = Field(ge=1,description="要收藏的谜题编号")


class FavoriteResponse(BaseModel):
    """返回给前端的收藏记录"""
    model_config = ConfigDict(from_attributes=True)
    id: int
    puzzle_id: int
    created_at: str


class HintRequest(BaseModel):
    """POST /ai/hint 的请求体：给一个谜底，让 AI 出一句提示。"""

    word: str = Field(min_length=1, max_length=10, description="谜底汉字")
    difficulty: Literal["easy", "normal", "hard"] = Field(
        default="normal", description="难度，影响提示的隐晦程度"
    )


class HintResponse(BaseModel):
    """AI 返回的提示语。"""

    word: str
    hint: str

class UserRegister(BaseModel):
    """注册请求体：只收用户名和明文密码两样东西。"""
    username: str = Field(min_length=3, max_length=20, description="用户名 3-20 位")
    password: str = Field(min_length=6, max_length=64, description="密码至少 6 位")


class UserResponse(BaseModel):
    """返回给前端的用户信息。注意：没有 hashed_password。"""
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    created_at: str


class Token(BaseModel):
    """登录成功后返回的令牌。"""
    access_token: str
    token_type: str = "bearer"



class AIPuzzleRequest(BaseModel):
    """POST /ai/puzzle 的请求体：给一个汉字 + 难度，让 AI 编一道完整谜题。"""

    word: str = Field(min_length=1, max_length=10, description="谜底汉字")
    difficulty: Literal["easy", "normal", "hard"] = Field(
        default="normal", description="难度，影响谜面隐晦程度"
    )


class AIPuzzleResponse(BaseModel):
    """AI 编好并存库后的谜题。故意不返回 answer，防止把谜底剧透给玩家。"""

    model_config = ConfigDict(from_attributes=True)
    id: int
    word: str
    difficulty: str
    hint: str | None = None
    created_at: str


class PlayPuzzleResponse(BaseModel):
    """出给玩家的一道题：只有谜面，绝不包含谜底 word。

    注意这里不用 from_attributes：字段名要"翻译"一遍
    （数据库的 answer 是谜面、word 是谜底，命名反直觉），
    所以在路由里手动构造，顺便算出谜底字数。
    """

    id: int
    riddle: str = Field(description="谜面")
    hint: str | None = Field(default=None, description="提示，可能为空")
    difficulty: str
    length: int = Field(description="谜底字数，给玩家一个参照")


class GuessRequest(BaseModel):
    """玩家提交的猜测。"""

    puzzle_id: int = Field(ge=1, description="题目编号")
    guess: str = Field(min_length=1, max_length=10, description="你猜的答案")


class GuessResponse(BaseModel):
    """判题结果。猜对才把谜底交出来，猜错只给提示，不剧透。"""

    correct: bool
    message: str
    answer: str | None = Field(default=None, description="谜底，只有猜对时才返回")
    hint: str | None = Field(default=None, description="猜错时给的提示")
