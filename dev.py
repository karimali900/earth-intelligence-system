#!/usr/bin/env python3
"""
Development script with live reload
"""
import subprocess
import sys
import time
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class ReloadHandler(FileSystemEventHandler):
    def on_modified(self, event):
        if event.src_path.endswith('.py'):
            print(f"📝 Changes detected: {event.src_path}")
            print("🔄 Restarting server...")
            # Kill current process and restart
            sys.exit(0)

def run_dev():
    # Start API server
    print("🚀 Starting development server...")
    cmd = ["uvicorn", "src.api.app:app", "--host", "0.0.0.0", "--port", "5000", "--reload"]
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n👋 Shutting down...")
    except subprocess.CalledProcessError:
        print("❌ Server crashed. Restarting...")

if __name__ == "__main__":
    run_dev()
