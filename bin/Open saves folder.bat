@echo off
rem opens the folder where LifeGenGenetics.exe keeps your Clans (and makes it if it isn't there yet)
set "SAVES=%LocalAppData%\LifeGenGenetics\LifeGenGenetics\saves"
if not exist "%SAVES%" mkdir "%SAVES%"
start "" "%SAVES%"
