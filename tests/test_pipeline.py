"""功能A：非标负荷表理解与计算 — 集成测试。"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
load_dotenv(dotenv_path=PROJECT_ROOT / '.env')

os.environ.setdefault('PADDLE_PDX_CACHE_HOME', 'G:\\paddle_models')

from src.pipeline import LoadTablePipeline

ARK_API_KEY = os.environ.get("ARK_API_KEY")

if __name__ == "__main__":
    test_file = PROJECT_ROOT / "data" / "input" / "sample_load_table.xlsx"
    output_file = PROJECT_ROOT / "output" / "load_result.xlsx"
    output_file.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 50)
    print("开始运行功能A：非标负荷表理解与计算")
    print("=" * 50)

    pipeline = LoadTablePipeline(llm_api_key=ARK_API_KEY)
    pipeline.run(str(test_file), str(output_file))

    print(f"\n功能A验证完成！请查看 {output_file} 文件。")
