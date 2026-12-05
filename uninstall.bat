@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%P in ("py.exe -3" python.exe python3.exe) do (
    %%~P -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
    if not errorlevel 1 (
        set "rd_skills_python=%%~P"
        goto run
    )
)
echo rd-skills requires Python 3.11 or newer on PATH. >&2
exit /b 1

:run
%rd_skills_python% "%~dp0installers\interactive.py" uninstall %*
exit /b %errorlevel%
