@echo off
title NxtGen ERP trial - stop
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0trial.ps1" stop
