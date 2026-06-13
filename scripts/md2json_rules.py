"""将审查规则 Markdown 文件转换为 JSON 格式。"""
import re
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def parse_md_to_json(md_file_path, json_file_path):
    with open(md_file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    pattern = r'\*\*Q(\d+)\*\*\n\n问题：(.*?)\n\n答案：\n\n(.*?)(?=\n\n\*\*Q\d+\*\*|\n\n## |\Z)'
    matches = re.findall(pattern, content, re.DOTALL)

    rules = []
    for q_id, question, answer_text in matches:
        fields = {
            '检查项': '',
            '规范依据': '',
            '判定标准': '',
            '违规判据': '',
            '处理建议': ''
        }
        for field in fields.keys():
            field_pattern = rf'\[{re.escape(field)}\](.*?)(?=\n\[|$)'
            m = re.search(field_pattern, answer_text, re.DOTALL)
            if m:
                fields[field] = m.group(1).strip()

        rules.append({
            'id': f'Q{q_id}',
            'question': question.strip(),
            'answer': fields
        })

    with open(json_file_path, 'w', encoding='utf-8') as f:
        json.dump(rules, f, ensure_ascii=False, indent=2)
    print(f'成功转换 {len(rules)} 条规则，保存至 {json_file_path}')


if __name__ == "__main__":
    md_path = PROJECT_ROOT / "data" / "rules" / "KB_Rules.md"
    json_path = PROJECT_ROOT / "data" / "rules" / "electrical_review_rules.json"
    parse_md_to_json(md_path, json_path)
