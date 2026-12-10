"""全局异常处理。让所有错误都长成同一个形状。"""
import logging
import time
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.status_code, "message": str(exc.detail)},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # 422 的原始 detail 是一大坨，挑出第一条给人看
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(x) for x in first.get("loc", [])[1:]) or "请求体"
        return JSONResponse(
            status_code=422,
            content={
                "code": 422,
                "message": f"{field}: {first.get('msg', '参数有误')}",
                "detail": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        # 绝对不要把 str(exc) 返回给前端——里面可能有 SQL、文件路径、密钥
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": "服务器内部错误，请稍后重试"},
        )
logger = logging.getLogger("puzzlebox")


def register_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        cost_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %s  %.1fms",
            request.method, request.url.path, response.status_code, cost_ms,
        )
        return response
