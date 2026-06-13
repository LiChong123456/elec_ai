"""验证 .env 环境变量是否正确加载。"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / '.env')

print(f"当前Python解释器: {sys.executable}")
print(f"工作目录: {os.getcwd()}")
print(f"API_KEY环境变量值: {os.environ.get('ENDPOINT_ID_deepseekV3_2')}")
