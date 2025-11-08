@echo off
setlocal

REM 一键打包为可执行文件（无需额外环境即可运行）
REM 依赖：已安装 Python（用于打包阶段），用户运行时无需Python

cd /d "%~dp0"
echo [1/4] 安装后端依赖...
pip install -r backend\requirements.txt || goto :error

echo [2/4] 安装 PyInstaller...
pip install pyinstaller || goto :error

echo [3/4] 开始打包...
REM 说明：
REM - --onefile 生成单一EXE；运行时自动解压资源到临时目录
REM - --add-data 将前端目录与初始数据库一起打包
REM - 分号用于分隔源与目标路径（Windows规范）

pyinstaller ^
  --onefile ^
  --name "网站监测系统" ^
  --add-data "frontend;frontend" ^
  --add-data "backend\instance\monitoring.db;backend\instance" ^
  backend\app.py || goto :error

echo [4/4] 打包完成。
echo 输出文件：%CD%\dist\网站监测系统.exe
echo 运行后自动打开浏览器访问 http://127.0.0.1:5000/
echo 数据库将保存在 同目录\data\monitoring.db（首次运行自动创建/复制）。
goto :end

:error
echo 打包失败，请检查依赖或网络连接。
exit /b 1

:end
endlocal