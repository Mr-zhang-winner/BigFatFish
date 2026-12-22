@echo off
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

set "PY="
set "PYW="

rem 1) 项目目录里自带的 Python（便携版 / 虚拟环境）
call :check "%~dp0python\python.exe"
call :check "%~dp0.venv\Scripts\python.exe"
call :check "%~dp0venv\Scripts\python.exe"

rem 2) 用 py 启动器枚举已安装的 Python（不受 PATH 顺序影响）
for %%V in (3.13 3.12 3.11 3.10 3.9 3) do (
    if not defined PY (
        for /f "delims=" %%P in ('py -%%V -c "import sys; print(sys.executable)" 2^>nul') do call :check "%%P"
    )
)

rem 3) PATH 里的 python（跳过 WindowsApps 的微软商店占位符）
if not defined PY (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo "%%P" | findstr /i /c:"WindowsApps" >nul || call :check "%%P"
    )
)

rem 4) 常见安装位置里再找一遍
for %%D in (
    "%LOCALAPPDATA%\Programs\Python\Python313"
    "%LOCALAPPDATA%\Programs\Python\Python312"
    "%LOCALAPPDATA%\Programs\Python\Python311"
    "%LOCALAPPDATA%\Programs\Python\Python310"
    "%LOCALAPPDATA%\Programs\Python\Python39"
    "D:\ProgramData\anaconda3"
    "C:\ProgramData\anaconda3"
    "%USERPROFILE%\anaconda3"
    "%USERPROFILE%\miniconda3"
    "D:\anaconda3"
    "D:\miniconda3"
) do (
    if not defined PY call :check "%%~D\python.exe"
)

rem 5) 没有现成带 PyQt5 的，就挑一个真正的 Python 准备装依赖
if not defined PY call :pick "%~dp0python\python.exe"
if not defined PY call :pick "%~dp0.venv\Scripts\python.exe"
if not defined PY call :pick "%~dp0venv\Scripts\python.exe"
if not defined PY (
    for %%V in (3.13 3.12 3.11 3.10 3.9 3) do (
        if not defined PY (
            for /f "delims=" %%P in ('py -%%V -c "import sys; print(sys.executable)" 2^>nul') do call :pick "%%P"
        )
    )
)
if not defined PY (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo "%%P" | findstr /i /c:"WindowsApps" >nul || call :pick "%%P"
    )
)
if not defined PY (
    for %%D in (
        "%LOCALAPPDATA%\Programs\Python\Python313"
        "%LOCALAPPDATA%\Programs\Python\Python312"
        "%LOCALAPPDATA%\Programs\Python\Python311"
        "%LOCALAPPDATA%\Programs\Python\Python310"
        "%LOCALAPPDATA%\Programs\Python\Python39"
        "D:\ProgramData\anaconda3"
        "C:\ProgramData\anaconda3"
        "%USERPROFILE%\anaconda3"
        "%USERPROFILE%\miniconda3"
        "D:\anaconda3"
        "D:\miniconda3"
    ) do (
        if not defined PY call :pick "%%~D\python.exe"
    )
)

if not defined PY (
    echo 没有找到可用的 Python，请先安装 Python 3.9 或更高版本（安装时勾选 Add Python to PATH）。
    pause
    exit /b 1
)

"%PY%" -c "import PyQt5" >nul 2>nul
if errorlevel 1 (
    echo 当前 Python 缺少界面库 PyQt5，正在安装（只需一次）...
    "%PY%" -m pip install PyQt5 --quiet --disable-pip-version-check
    if errorlevel 1 (
        echo PyQt5 安装失败，请检查网络，或手动执行：
        echo "%PY%" -m pip install PyQt5
        pause
        exit /b 1
    )
)

if defined PYW (
    start "" /D "%~dp0" "%PYW%" "%~dp0main.py"
) else (
    start "" /D "%~dp0" "%PY%" "%~dp0main.py"
)
exit /b 0

:check
rem 如果这个 Python 已经能 import PyQt5，就用它
if defined PY exit /b 0
set "CAND=%~1"
if not exist "%CAND%" exit /b 0
echo "%CAND%" | findstr /i /c:"WindowsApps" >nul && exit /b 0
"%CAND%" -c "import PyQt5" >nul 2>nul
if errorlevel 1 exit /b 0
call :setpy "%CAND%"
exit /b 0

:pick
rem 还没找到带 PyQt5 的，先记下一个可运行的 Python，后面装 PyQt5
if defined PY exit /b 0
set "CAND=%~1"
if not exist "%CAND%" exit /b 0
echo "%CAND%" | findstr /i /c:"WindowsApps" >nul && exit /b 0
"%CAND%" -c "import sys" >nul 2>nul
if errorlevel 1 exit /b 0
call :setpy "%CAND%"
exit /b 0

:setpy
set "PY=%~1"
set "PYDIR=%~dp1"
if exist "%PYDIR%pythonw.exe" (
    set "PYW=%PYDIR%pythonw.exe"
) else (
    set "PYW=%~1"
)
exit /b 0