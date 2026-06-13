import os
from pathlib import Path

from dotenv import load_dotenv

from src.pipeline import LoadTablePipeline

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(dotenv_path=PROJECT_ROOT / '.env')

os.environ.setdefault('PADDLE_PDX_CACHE_HOME', 'G:\\paddle_models')

if __name__ == "__main__":
    test_file = PROJECT_ROOT / "data" / "input" / "sample_load_table.xlsx"
    output_file = PROJECT_ROOT / "output" / "load_result.xlsx"
    output_file.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 50)
    print("开始运行功能A：非标负荷表理解与计算")
    print("=" * 50)

    pipeline = LoadTablePipeline()
    pipeline.run(str(test_file), str(output_file))

    print(f"\n功能A验证完成！请查看 {output_file} 文件。")