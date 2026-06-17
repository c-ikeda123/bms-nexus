@echo off
chcp 65001 >nul
setlocal

rem このバッチが置かれているフォルダを基準にして実行する
cd /d "%~dp0"

rem 依存関係はグローバル環境ではなく、プロジェクト内の venv に閉じ込める
set "VENV_DIR=%~dp0venv"
set "VENV_PYTHON=%VENV_DIR%\Scripts\python.exe"
set "VENV_ACTIVATE=%VENV_DIR%\Scripts\activate.bat"
set "DEPS_MARKER=%VENV_DIR%\.requirements-installed"
if not defined PYTHON set "PYTHON=py -3"

echo BMS Nexus を起動します...
echo.

rem 初回起動時など、venv がまだ無い場合だけ作成する
if not exist "%VENV_PYTHON%" (
    echo 仮想環境を作成しています: "%VENV_DIR%"
    %PYTHON% -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo.
        echo 仮想環境の作成に失敗しました。
        echo Python 3 がインストールされていて、py ランチャーから使えるか確認してください。
        pause
        exit /b 1
    )
)

rem 以降の python / pip は venv 内のものを使う
call "%VENV_ACTIVATE%"
if errorlevel 1 (
    echo.
    echo 仮想環境を有効化できませんでした。
    pause
    exit /b 1
)

rem requirements.txt が更新されていたら依存関係を入れ直す
set "INSTALL_DEPS="
if not exist "%DEPS_MARKER%" set "INSTALL_DEPS=1"

if exist "%DEPS_MARKER%" (
    python -c "import os, sys; sys.exit(0 if os.path.getmtime('requirements.txt') <= os.path.getmtime(r'%DEPS_MARKER%') else 1)"
    if errorlevel 1 set "INSTALL_DEPS=1"
)

rem 初回、または requirements.txt 更新後のみ pip install を実行する
if defined INSTALL_DEPS (
    echo 必要なライブラリを仮想環境に入れています...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ライブラリのインストールに失敗しました。
        pause
        exit /b 1
    )
    echo installed> "%DEPS_MARKER%"
) else (
    echo ライブラリは準備済みです。
)

rem launcher.py がGUIランチャーとローカルWebサーバーを起動する
echo.
echo 起動成功です。ランチャー画面を開きます。
python launcher.py %*

if errorlevel 1 (
    echo.
    echo アプリがエラーで終了しました。
    pause
    exit /b 1
)

endlocal
