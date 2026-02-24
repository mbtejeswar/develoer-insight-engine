#!/usr/bin/env python3
import subprocess
import sys
import time
import os

# Kill any existing server on port 8000
try:
    subprocess.run(['lsof', '-ti:8000', '-s', 'kill', '-9'], shell=False, check=True)
except:
    pass

# Set environment
env = os.environ.copy()
env['PATH'] = subprocess.os.environ['PATH']

# Start server
print('Starting ReqClarify Agent server...')
proc = subprocess.Popen(
    [sys.executable, 'src/main.py'],
    env=env,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL
)

print(f'✅ Server started (PID: {proc.pid})')
print('Waiting 3 seconds for startup...')

time.sleep(3)

# Test health
import requests
try:
    response = requests.get('http://127.0.0.1:8000/health')
    if response.status_code == 200:
        data = response.json()
        print(f'✅ Health check passed!')
        print(f'   Service: {data.get("service")}')
        print(f'   Version: {data.get("version")}')
        print(f'   Status: {data.get("status")}')
    else:
        print(f'❌ Health check failed: {response.status_code}')
except Exception as e:
    print(f'❌ Error: {e}')

print()
print('Server is running. Press Ctrl+C to stop.')
proc.wait()
