"""验证 PaddleOCR 环境是否正常。"""
import os
import sys

os.environ['PADDLE_PDX_CACHE_HOME'] = os.environ.get('PADDLE_PDX_CACHE_HOME', 'G:\\paddle_models')
os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "TRUE"

print(f"Python 版本: {sys.version}")

try:
    from paddleocr import PaddleOCR
    ocr = PaddleOCR(lang="ch")
    print("PaddleOCR 初始化成功！")
    print("环境完全正常，可以使用！")
except Exception as e:
    print(f"错误: {e}")
