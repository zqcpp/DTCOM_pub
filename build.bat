@echo off
cd  C:\Users\Lenovo\Desktop\zqc\SJL_ports


python -m PyInstaller --onefile --noconsole --name ZqcppSerTool --icon=1.ico --clean --exclude-module tkinter --exclude-module test --exclude-module asyncio --exclude-module email --exclude-module http --exclude-module xmlrpc --exclude-module xml --upx-dir "C:\Users\Lenovo\Desktop\zqc\tools\upx-5.0.2-win64" .\main.py
