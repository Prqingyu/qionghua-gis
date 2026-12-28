@echo off
cd /d "C:\Users\sango\Documents\deepseek-harness\default-workspace\GIS-ImperialGarden"
"E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe" "automation\sync_latest.py" >> "automation\logs\sync_task.log" 2>&1
