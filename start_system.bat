@echo off
echo 正在启动网站监测系统...
echo.

REM 启动Flask后端服务
echo 启动后端服务...
cd /d "%~dp0backend"
start cmd /k "python app.py"

REM 等待后端启动
timeout /t 3 /nobreak > nul

REM 启动前端界面
echo.
echo 启动前端界面...
cd /d "%~dp0frontend"
start cmd /k "python -m http.server 8080"

REM 等待前端启动
timeout /t 2 /nobreak > nul

echo.
echo 系统启动完成！
echo.
echo 请访问以下地址使用系统：
echo 前端界面: http://localhost:8080
echo API文档: http://localhost:5000
echo.
echo 按任意键关闭所有服务...
pause > nul

REM 关闭Python进程
taskkill /F /IM python.exe > nul 2>&1
taskkill /F /IM pythonw.exe > nul 2>&1

echo 系统已关闭。
timeout /t 2 /nobreak > nul