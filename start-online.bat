@echo off
chcp 936 >nul
cd /d D:\fastapi-day1

echo ============================================
echo    汉字谜盒 - 一键上线
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [错误] 找不到虚拟环境 .venv
    echo 请确认这个文件放在 D:\fastapi-day1 目录下
    pause
    exit /b 1
)

if not exist "D:\cloudflared\cloudflared.exe" (
    echo [错误] 找不到 cloudflared.exe
    echo 请确认它在 D:\cloudflared\ 目录下
    pause
    exit /b 1
)

echo [1/3] 检查 8000 端口...
".venv\Scripts\python.exe" -c "import socket,sys; s=socket.socket(); s.settimeout(1); r=s.connect_ex(('127.0.0.1',8000)); s.close(); sys.exit(0 if r==0 else 1)"
if %errorlevel%==0 (
    echo     API 服务已在运行，跳过启动
) else (
    echo     启动 API 服务...
    start "汉字谜盒 API" cmd /c ".venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000"
    echo     等待服务就绪...
    timeout /t 6 /nobreak >nul
)

echo.
echo [2/3] 建立 Cloudflare 隧道...
echo.
echo --------------------------------------------
echo  下面出现 https://xxxx.trycloudflare.com
echo  那个地址就是你的公网网址，可以发给任何人
echo.
echo  这个窗口关掉 = 网站下线
echo --------------------------------------------
echo.

echo [3/3] 隧道启动中...
"D:\cloudflared\cloudflared.exe" tunnel --no-autoupdate --url http://127.0.0.1:8000

echo.
echo 隧道已断开。
echo 提示：API 服务窗口如果还开着，可以在任务栏手动关掉。
pause
