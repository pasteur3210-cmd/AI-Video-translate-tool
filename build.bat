@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is required only on the build computer. Use GitHub Actions. & exit /b 1)
python -m pip install -r requirements-dev.txt || exit /b 1
if exist deployment\tools_manifest.json (
  python scripts\verify_bundle.py deployment || exit /b 1
) else (
  python scripts\prepare_dependencies.py --destination deployment || exit /b 1
)
set "PATH=%CD%\deployment\tools\ffmpeg;%PATH%"
python -m compileall -q main.py atvt scripts tests release_gate.py || exit /b 1
python -m unittest discover -s tests -v || exit /b 1
python -m PyInstaller --clean --noconfirm AITrainingVideo.spec || exit /b 1
xcopy /E /I /Y deployment\tools dist\AITrainingVideoTool\tools >nul || exit /b 1
xcopy /E /I /Y deployment\models dist\AITrainingVideoTool\models >nul || exit /b 1
xcopy /E /I /Y deployment\THIRD_PARTY_NOTICES dist\AITrainingVideoTool\THIRD_PARTY_NOTICES >nul || exit /b 1
copy /Y deployment\tools_manifest.json dist\AITrainingVideoTool\ >nul || exit /b 1
copy /Y README.md dist\AITrainingVideoTool\ >nul || exit /b 1
copy /Y docs\WINDOWS_UAT_CN.md dist\AITrainingVideoTool\ >nul || exit /b 1
copy /Y docs\OPERATION_CN.md dist\AITrainingVideoTool\ >nul || exit /b 1
copy /Y docs\OPERATION_CN.html dist\AITrainingVideoTool\ >nul || exit /b 1
python scripts\verify_bundle.py dist\AITrainingVideoTool --smoke || exit /b 1
python release_gate.py --dist dist || exit /b 1
echo Build completed. Windows UAT still required.
