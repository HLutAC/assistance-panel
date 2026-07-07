import os
import json
from dotenv import load_dotenv

CORE_DIR = os.path.dirname(os.path.abspath(__file__))  # backend/app/core
APP_DIR = os.path.dirname(CORE_DIR)  # backend/app
BACKEND_DIR = os.path.dirname(APP_DIR)  # backend
PROJECT_ROOT = os.path.abspath(os.path.join(BACKEND_DIR, ".."))  # informes

# Load environment variables from PROJECT_ROOT/.env
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

SECRET_KEY = os.getenv("SECRET_KEY", "polaris-super-secret-key-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 600

DEVICES_CONFIG_FILE = os.path.join(BACKEND_DIR, "devices.json")
MAPPING_CONFIG_FILE = os.path.join(BACKEND_DIR, "config.json")
PERSONAL_INFO_CSV_FILE = os.path.join(BACKEND_DIR, "Personal_information.csv")
UPLOAD_DIR = os.path.join(BACKEND_DIR, "uploads")

os.makedirs(UPLOAD_DIR, exist_ok=True)

# Load Devices Config
DEVICES_CONFIG = []
if os.path.exists(DEVICES_CONFIG_FILE):
    with open(DEVICES_CONFIG_FILE, 'r', encoding='utf-8') as f:
        DEVICES_CONFIG = json.load(f)

# Flat list of all device IPs for status check
ALL_IPS = [item['ip'] for group in DEVICES_CONFIG for item in group.get('items', [])]
