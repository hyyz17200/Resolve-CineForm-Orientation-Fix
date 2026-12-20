@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" (
  echo Windows x64 with the .NET Framework 4.8 compiler is required.
  goto failed
)
if not exist build mkdir build
echo Building the orientation tool locally...
"%CSC%" /nologo /target:exe /platform:x64 /optimize+ /warnaserror /out:build\Orientation.exe src\Console.cs src\Files.cs src\Orientation.cs
if errorlevel 1 goto failed
if /i "%~1"=="--build" exit /b 0
"build\Orientation.exe"
set "result=%errorlevel%"
pause
exit /b %result%
:failed
echo Build failed. Extract the whole project into a writable local folder.
if /i not "%~1"=="--build" pause
exit /b 1
