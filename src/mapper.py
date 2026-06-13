# src/mapper.py
import os
import json
import pandas as pd
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()


# ==================== SemanticFieldMapper ====================
class SemanticFieldMapper:
    TARGET_FIELDS = {
        "device_id": "设备唯一标识或编号",
        "device_name": "设备名称或描述",
        "device_type": "设备类型（如电机、照明、插座等）",
        "rated_power_kw": "额定功率(kW)，注意单位可能是kW或KVA",
        "quantity": "设备台数或数量",
        "demand_factor": "需要系数Kd，工作制相关，若无明确标注可留空",
        "efficiency": "效率η，若无标注可留空",
        "power_factor": "功率因数cosφ，若无标注可留空",
        "location": "设备安装位置或配电箱编号"
    }

    def __init__(self, api_key: str = None, model: str = None):
        if api_key is None:
            api_key = os.environ.get("ARK_API_KEY")
            if not api_key:
                raise ValueError("请设置 ARK_API_KEY 环境变量或在 .env 文件中定义")
        if model is None:
            model = "ep-20260410185507-cbkqb"  # 请替换为你的接入点ID
        base_url = "https://ark.cn-beijing.volces.com/api/v3"
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    def map_columns(self, df: pd.DataFrame) -> tuple:
        column_names = list(df.columns)
        sample_data = df.head(5).to_string()
        prompt = f"""你是一个电气工程数据处理专家。请分析以下Excel表格的列名和样本数据，判断每一列对应哪个标准字段。

标准字段定义：
{json.dumps(self.TARGET_FIELDS, ensure_ascii=False, indent=2)}

表格的列名为：{column_names}

表格样本数据（前5行）：
{sample_data}

请返回一个JSON对象，格式为：{{"原始列名": "标准字段名"}}。
如果某列无法匹配任何标准字段，则不包含在结果中。
只返回JSON，不要包含其他说明文字。"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )
        content = response.choices[0].message.content

        # --- 新增：清洗返回内容，提取纯JSON ---
        import re
        # 尝试提取 ```json ... ``` 中的内容
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', content, re.DOTALL)
        if json_match:
            content = json_match.group(1)
        else:
            # 尝试提取第一个花括号包裹的完整JSON对象
            json_match = re.search(r'(\{.*\})', content, re.DOTALL)
            if json_match:
                content = json_match.group(1)
            else:
                # 如果都没有，则保持原样（但可能仍会失败）
                pass

        # 打印调试信息（排查时可开启）
        print(f"  [DEBUG] 清洗后待解析内容: {content[:200]}...")

        mapping = json.loads(content)
        # --- 后续代码不变 ---
        df_standard = pd.DataFrame()
        for src_col, target_field in mapping.items():
            if src_col in df.columns:
                df_standard[target_field] = df[src_col]
        for field in self.TARGET_FIELDS.keys():
            if field not in df_standard.columns:
                df_standard[field] = None
        return mapping, df_standard
