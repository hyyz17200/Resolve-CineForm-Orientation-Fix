@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
call .\Start.cmd --build || exit /b 1
"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 /warnaserror /out:build\FileTests.exe src\Files.cs tests\Files.cs || exit /b 1
"build\FileTests.exe" || exit /b 1
"build\Orientation.exe" --help || exit /b 1
"build\Orientation.exe" --check "%CD%\build\missing\Resolve.exe" >nul 2>&1
if not "%errorlevel%"=="1" exit /b 1
exit /b 0
