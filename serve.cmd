@echo off
rem Serves the backend on this PC only; Cloudflare Tunnel publishes it.
cd /d "%~dp0"
venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 --threads=8 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto reware.wsgi:application
