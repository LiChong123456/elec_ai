# src/cleaner.py
import re
import pandas as pd


# ==================== DataCleaner ====================
class DataCleaner:
    @staticmethod
    def extract_number(text) -> float:
        if pd.isna(text):
            return 0.0
        if isinstance(text, (int, float)):
            return float(text)
        match = re.search(r'-?\d+\.?\d*', str(text))
        return float(match.group()) if match else 0.0

    @classmethod
    def clean_dataframe(cls, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        numeric_fields = ["rated_power_kw", "quantity", "demand_factor", "efficiency", "power_factor"]
        for field in numeric_fields:
            if field in df.columns:
                # 转为字符串提取数字，再转 float
                df[field] = df[field].astype(str).apply(cls.extract_number).astype(float)

        # 默认值字典
        defaults = {
            "quantity": 1.0,
            "demand_factor": 0.8,
            "efficiency": 0.9,
            "power_factor": 0.85,
        }
        for field, default in defaults.items():
            if field in df.columns:
                # 如果整列都是0，则视为未提供，用默认值填充
                if (df[field] == 0).all():
                    df[field] = default
                else:
                    # 只填充 NaN（通常不会有了，但保留）
                    df[field] = df[field].fillna(default)
            else:
                # 如果列不存在，则创建并赋默认值
                df[field] = default
        print(df.head())
        # 过滤掉功率为0或无效的行
        if "rated_power_kw" in df.columns:
            df = df[df["rated_power_kw"] > 0]
        return df

    @classmethod
    def validate(cls, df: pd.DataFrame) -> tuple:
        errors = []
        required = ["device_name", "rated_power_kw"]
        for field in required:
            if field not in df.columns or df[field].isna().all():
                errors.append(f"缺失必要字段: {field}")
        if "demand_factor" in df.columns:
            if (df["demand_factor"] < 0).any() or (df["demand_factor"] > 1).any():
                errors.append("需要系数(Kd)超出合理范围[0,1]")
        if "power_factor" in df.columns:
            if (df["power_factor"] < 0).any() or (df["power_factor"] > 1).any():
                errors.append("功率因数超出合理范围[0,1]")
        return len(errors) == 0, errors
       