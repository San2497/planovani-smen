@echo off
rem Spusti aplikaci dvojklikem, bez vyvojoveho prostredi.
rem Spoustec "py" je soucasti bezne instalace Pythonu. Kdyz chybi, zkusi se "python".
set SPOUSTEC=python
where py >nul 2>nul && set SPOUSTEC=py
%SPOUSTEC% "%~dp0..\src\main.py" %*
rem Pri chybe nechat okno otevrene, aby sla precist.
if errorlevel 1 pause
