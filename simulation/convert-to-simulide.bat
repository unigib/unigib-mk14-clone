@echo off
@echo Generating a draft; existing output will not be overwritten.
python.exe "%~dp0kicad_to_simulide.py" "%~dp0unigib-mk14-clone.net"
exit /b %errorlevel%
