@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is required only on the build computer. Use GitHub Actions. & exit /b 1)
python -m pip install -r requirements-dev.txt || exit /b 1
python -m compileall -q main.py atvt scripts tests release_gate.py || exit /b 1
python -m unittest discover -s tests -v || exit /b 1
python -m PyInstaller --clean --noconfirm AITrainingVideo.spec || exit /b 1
python release_gate.py --dist dist || exit /b 1
echo Build completed. This is a release candidate; Windows UAT still required.
