@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title AI 写稿助手 - 启动中

echo ╔══════════════════════════════════════╗
echo ║      📝 AI 写稿助手 - 启动程序       ║
echo ╚══════════════════════════════════════╝
echo.

REM ── 配置 ────────────────────────────────
set "PYTHON=python"
set "PORT=8501"

REM ── 检测 Python ─────────────────────────
where %PYTHON% >nul 2>nul
if %ERRORLEVEL% neq 0 (
    REM 尝试常见安装路径
    set "FOUND="
    for %%p in (
        "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
        "C:\Python313\python.exe"
        "C:\Python312\python.exe"
        "C:\Python311\python.exe"
    ) do (
        if exist "%%~p" (
            set "PYTHON=%%~p"
            set "FOUND=1"
            goto :found_python
        )
    )
    :found_python
    if not defined FOUND (
        echo ❌ 未检测到 Python 3.10+
        echo.
        echo 请先安装 Python：https://www.python.org/downloads/
        echo 安装时勾选「Add Python to PATH」
        echo.
        echo 安装完成后重新运行本程序即可。
        echo.
        pause
        exit /b 1
    )
)

echo ✅ 检测到 Python
"%PYTHON%" --version

REM ── 升级 pip ────────────────────────────
echo.
echo [1/3] 准备环境...
"%PYTHON%" -m pip install --upgrade pip -q

REM ── 安装依赖 ────────────────────────────
echo [2/3] 安装依赖（首次较慢，后续秒过）...
"%PYTHON%" -m pip install -r "%~dp0requirements.txt" -q
if %ERRORLEVEL% neq 0 (
    echo.
    echo ⚠ 安装失败，重试中...
    "%PYTHON%" -m pip install -r "%~dp0requirements.txt" --user -q
)
if %ERRORLEVEL% neq 0 (
    echo ❌ 依赖安装失败，请检查网络连接
    pause
    exit /b 1
)

REM ── 启动 ────────────────────────────────
echo [3/3] 启动应用...
echo.
echo 🔗 正在打开浏览器...
echo.
echo ⚡ 如果浏览器没有自动打开，请手动访问：
echo    http://localhost:%PORT%
echo.
start "" http://localhost:%PORT%

"%PYTHON%" -m streamlit run "%~dp0app.py" --server.port=%PORT% --server.headless=true --browser.gatherUsageStats=false

if %ERRORLEVEL% neq 0 (
    echo.
    echo ❌ 启动失败，请检查报错信息
    pause
)
