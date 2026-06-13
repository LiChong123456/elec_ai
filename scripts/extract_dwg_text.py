"""从 DXF/DWG 图纸中提取文字和标注，保存到 Excel。"""
import argparse
import os
from pathlib import Path

import ezdxf
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def extract_dwg_text(dwg_path: str, output_excel: str = "dwg_extracted.xlsx") -> str:
    doc = ezdxf.readfile(dwg_path)
    msp = doc.modelspace()

    text_data = []
    for entity in msp.query('TEXT MTEXT'):
        text = entity.plain_text()
        x, y, z = entity.dxf.insert
        text_data.append({
            "text": text,
            "x": x,
            "y": y,
            "layer": entity.dxf.layer
        })

    output_path = Path(output_excel)
    if not output_path.is_absolute():
        output_path = PROJECT_ROOT / "output" / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(text_data)
    df.to_excel(output_path, index=False)
    print(f"已提取 {len(text_data)} 条文本，保存到 {output_path}")
    return str(output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从 DXF/DWG 图纸提取文字")
    parser.add_argument("input", nargs="?", help="输入图纸路径（默认: data/input/）")
    parser.add_argument("-o", "--output", default="dwg_extracted.xlsx", help="输出 Excel 文件名")
    args = parser.parse_args()

    if args.input:
        input_path = args.input
    else:
        input_dir = PROJECT_ROOT / "data" / "input"
        dxf_files = list(input_dir.glob("*.dxf")) + list(input_dir.glob("*.dwg"))
        if not dxf_files:
            print(f"请在 {input_dir} 放置 DXF/DWG 文件，或通过命令行指定输入路径")
            raise SystemExit(1)
        input_path = str(dxf_files[0])

    extract_dwg_text(input_path, args.output)
