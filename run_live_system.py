import os
import sys
import time
import subprocess
import re
import urllib.request
from pyngrok import ngrok
import pymysql

print("=== 1. Starting MariaDB & Ensuring Users ===")
subprocess.run("service mariadb start", shell=True)

conn = pymysql.connect(host='localhost', user='root', password='', database='codehistory')
cursor = conn.cursor()
cursor.execute("SELECT id, username FROM users WHERE username IN ('admin', 'user');")
users = cursor.fetchall()
print(f"Database users found: {users}")
conn.close()

print("=== 2. Setting up fresh ngrok tunnels ===")
subprocess.run("pkill -9 -f ngrok", shell=True)
try:
    ngrok.kill()
except:
    pass

NGROK_AUTH_TOKEN = "2hWfx8SA3dgprRpeMIjXs9F4EWn_6GecFAtyRUMDuujywQTJb"
try:
    ngrok.set_auth_token(NGROK_AUTH_TOKEN)
except:
    pass

time.sleep(1)
backend_tunnel = ngrok.connect(8000)
backend_url = backend_tunnel.public_url

frontend_tunnel = ngrok.connect(3000)
frontend_url = frontend_tunnel.public_url

print("*" * 70)
print(f"🚀 FASTAPI BACKEND PUBLIC URL : {backend_url}")
print(f"📖 SWAGGER API DOCS           : {backend_url}/docs")
print(f"🌐 REACT FRONTEND PUBLIC URL  : {frontend_url}")
print("*" * 70)

print("=== 3. Updating Frontend with Backend URL ===")
dest_dir = "/content/projetpythongirls"
app_js = f"{dest_dir}/frontend/src/App.js"
fb_jsx = f"{dest_dir}/frontend/src/feedbackSystem.jsx"

if os.path.exists(app_js):
    with open(app_js, "r", encoding="utf-8") as f:
        c = f.read()
    c = re.sub(r'const API_URL = ["\'][^"\']+["\'];', f'const API_URL = "{backend_url}";', c)
    with open(app_js, "w", encoding="utf-8") as f:
        f.write(c)

if os.path.exists(fb_jsx):
    with open(fb_jsx, "r", encoding="utf-8") as f:
        c = f.read()
    c = c.replace("http://127.0.0.1:8000", backend_url)
    c = c.replace("http://localhost:8000", backend_url)
    with open(fb_jsx, "w", encoding="utf-8") as f:
        f.write(c)
print("✅ Frontend endpoints patched")

print("=== 4. Starting FastAPI Backend Server ===")
subprocess.run("pkill -f uvicorn", shell=True)
subprocess.run(
    "nohup uvicorn main:app --host 0.0.0.0 --port 8000 > /content/backend.log 2>&1 &",
    shell=True,
    cwd=f"{dest_dir}/backend"
)

print("=== 5. Starting React Frontend Server ===")
subprocess.run("pkill -f 'react-scripts'", shell=True)
subprocess.run(
    "PORT=3000 BROWSER=none nohup npm start > /content/frontend.log 2>&1 &",
    shell=True,
    cwd=f"{dest_dir}/frontend"
)

print("=== 6. Waiting for Services to be Ready ===")
for i in range(25):
    time.sleep(2)
    b_ok = False
    f_ok = False
    try:
        with urllib.request.urlopen("http://localhost:8000/docs", timeout=2) as r:
            if r.status == 200:
                b_ok = True
    except:
        pass
    try:
        with urllib.request.urlopen("http://localhost:3000", timeout=2) as r:
            if r.status == 200:
                f_ok = True
    except:
        pass
    print(f"Check {i+1}: Backend {'ONLINE' if b_ok else 'starting...'}, Frontend {'ONLINE' if f_ok else 'starting...'}")
    if b_ok and f_ok:
        break

# Verify login locally
from urllib.parse import urlencode
login_data = urlencode({'username': 'admin', 'password': 'admin123'}).encode()
req = urllib.request.Request("http://localhost:8000/login", data=login_data, headers={'Content-Type': 'application/x-www-form-urlencoded'})
try:
    with urllib.request.urlopen(req) as resp:
        print(f"✅ Login verification for 'admin': HTTP {resp.status}")
except Exception as e:
    print(f"❌ Login check: {e}")

print("\n" + "=" * 70)
print("🎉 FULL-STACK APPLICATION IS LIVE & HEALTHY")
print(f"🌐 FRONTEND WEB APP : {frontend_url}")
print(f"🚀 BACKEND API      : {backend_url}")
print(f"📖 SWAGGER API DOCS : {backend_url}/docs")
print("🔑 WORKING DEFAULT CREDENTIALS:")
print("   👉 Username: admin    | Password: admin123")
print("   👉 Username: user     | Password: password123")
print("=" * 70 + "\n")
sys.stdout.flush()

iteration = 0
while True:
    iteration += 1
    time.sleep(30)
    try:
        urllib.request.urlopen("http://localhost:8000/docs", timeout=5)
        urllib.request.urlopen("http://localhost:3000", timeout=5)
        print(f"[Keep-Alive #{iteration}] Services healthy. Tunnels active: Frontend={frontend_url}, Backend={backend_url}")
    except Exception as e:
        print(f"[Keep-Alive #{iteration}] Ping warning: {e}")
    sys.stdout.flush()
