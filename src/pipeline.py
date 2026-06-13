# src/pipeline.py
import os
import pandas as pd
from src.extractor import TableExtractor
from src.mapper import SemanticFieldMapper
from src.cleaner import DataCleaner
from src.calculator import ElectricalLoadCalculator
     
# ==================== LoadTablePipeline ====================
class LoadTablePipeline:
    def __init__(self, llm_api_key: str = None):
        self.extractor = TableExtractor()
        self.mapper = SemanticFieldMapper(api_key=llm_api_key)
        self.cleaner = DataCleaner()
        self.calculator = ElectricalLoadCalculator()

    def run(self, input_path: str, output_path: str = None) -> dict:
        print(f"[1/5] 正在识别表格: {input_path}")
        df_raw = self.extractor.extract(input_path)
        print(f"  识别完成，共 {len(df_raw)} 行，{len(df_raw.columns)} 列")
        print(f"  原始列名: {list(df_raw.columns)}")

        print("[2/5] 正在执行字段语义映射...")
        mapping, df_mapped = self.mapper.map_columns(df_raw)
        print(f"  映射结果: {mapping}")

        print("[3/5] 正在清洗数据...")
        df_clean = self.cleaner.clean_dataframe(df_mapped)
        # 添加调试输出
        print("  [DEBUG] 清洗后数据前两行:\n", df_clean.head(2).to_string())
        is_valid, errors = self.cleaner.validate(df_clean)
        if not is_valid:
            print(f"  ⚠️ 警告: 数据校验发现问题 - {errors}")
        else:
            print("  数据校验通过")

        print("[4/5] 正在执行负荷计算...")
        report = self.calculator.generate_load_report(df_clean)

        print("[5/5] 正在保存结果...")
        if output_path:
            self._save_report(report, output_path)
            print(f"  结果已保存至: {output_path}")

        overall = report["overall_summary"]
        print("\n" + "=" * 50)
        print("负荷计算汇总结果:")
        print(f"  设备总数: {overall['device_count']} 台")
        print(f"  总有功功率: {overall['total_active_power_kw']} kW")
        print(f"  总无功功率: {overall['total_reactive_power_kvar']} kvar")
        print(f"  总视在功率: {overall['total_apparent_power_kva']} kVA")
        print(f"  总计算电流: {overall['total_current_a']} A")
        print("=" * 50)

        return report

    def _save_report(self, report: dict, output_path: str):
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            report["device_details"].to_excel(writer, sheet_name="设备明细", index=False)
            if not report["location_summary"].empty:
                report["location_summary"].to_excel(writer, sheet_name="按位置汇总", index=False)
            pd.DataFrame([report["overall_summary"]]).to_excel(writer, sheet_name="总体汇总", index=False)

