@echo off
title NxtGen ERP trial - delete and start clean
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0trial.ps1" reset
