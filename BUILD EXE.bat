@echo off
setlocal
cd /d "%~dp0"

py -3.12 --version >nul 2>&1
if errorlevel 1 (
    echo Python 3.12 was not found. Install it from python.org, then run this file again.
    goto :failed
)

echo [1/4] Preparing a private build folder...
if not exist build_env py -3.12 -m venv build_env
if errorlevel 1 goto :failed
set "PY=build_env\Scripts\python.exe"

echo [2/4] Installing packages. The first time takes several minutes...
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install pyinstaller pyperclip keyboard sounddevice soundfile numpy edge-tts wordfreq Pillow rapidocr-onnxruntime pyphen faster-whisper pypdf uiautomation
if errorlevel 1 goto :failed

echo Optional: the smart helper (local AI model). The build goes on if this does not install.
"%PY%" -m pip install --only-binary=:all: "llama-cpp-python>=0.3.38" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
set "LLAMA="
"%PY%" -c "import llama_cpp" >nul 2>&1
if not errorlevel 1 set LLAMA=--collect-all llama_cpp

echo Collecting the licence texts of the libraries...
"%PY%" collect_licenses.py
if errorlevel 1 goto :failed

echo [3/4] Making the icon from your logo...
"%PY%" make_icon.py
if errorlevel 1 goto :failed
"%PY%" make_splash.py
if errorlevel 1 goto :failed

echo Downloading the large Danish word list...
"%PY%" get_words.py
set "WORDS="
if exist cor_da_v2.tsv.gz set WORDS=--add-data "cor_da_v2.tsv.gz;."
if not exist cor_da_v2.tsv.gz echo NOTE: building without the word list. The app will try to download it on first start.

echo [4/4] Building the EXE...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --splash splash.png ^
  --name WordBlind --icon app.ico --add-data "app.ico;." --add-data "app_light.ico;." --add-data "dict_da.txt.gz;." --add-data "dict_en.txt.gz;." --add-data "long_words_da.txt;." --add-data "long_words_en.txt;." --add-data "LICENSE;." --add-data "CREDITS.md;." --add-data "DICTIONARY LICENCES.txt;." --add-data "licenses;licenses" --add-data "third_party_licenses;third_party_licenses" %WORDS% ^
  --collect-all wordfreq --collect-all language_data --collect-all rapidocr_onnxruntime ^
  --collect-all pyphen --collect-all faster_whisper --collect-all uiautomation %LLAMA% ^
  --collect-all _sounddevice_data --collect-all _soundfile_data --hidden-import PIL._tkinter_finder ^
  dyslexia_assistant.py
if errorlevel 1 goto :failed

echo.
echo DONE. Your program is: dist\WordBlind.exe
explorer dist
pause
exit /b 0

:failed
echo.
echo The build stopped. Take a screenshot of this window to get help.
pause
exit /b 1
