#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
电气设计手册 Markdown 转换工具（完整版）
- 自动按标题切片
- 支持 HTML 表格提取
- 支持 LaTeX 公式提取
- 可选 AI 增强公式元数据
"""

import re
import os
import json
import time
from pathlib import Path
from collections import OrderedDict
from bs4 import BeautifulSoup
import requests
from dotenv import load_dotenv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / '.env')

# ==================== 配置区域 ====================
INPUT_DIR = r"G:\MinerU\1_PDFs347_PDF工业与民用配电设计手册第四版 上下册  第36次印刷(加书签)"  # 包含 full.md 的文件夹路径
OUTPUT_DIR = None                               # 输出目录，None 表示输出到 INPUT_DIR 内

# AI 增强配置（如不需要，将 ENABLE_AI_ENHANCE 设为 False）
ENABLE_AI_ENHANCE = True
API_KEY =os.environ.get("ARK_API_KEY")
ENDPOINT_ID = os.environ.get("ENDPOINT_ID_deepseekV3_2")
API_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
REQUEST_DELAY = 0.5
# =================================================

OUTPUT_KB_NAME = "knowledge_base.md"
OUTPUT_META_NAME = "metadata_rules.json"
OUTPUT_TABLES_NAME = "tables_rule.json"

# ---------------------------- 辅助函数 ----------------------------
def extract_yaml_front_matter(content):
    pattern = r'^---\s*\n(.*?)\n---\s*\n'
    match = re.match(pattern, content, re.DOTALL)
    if match:
        yaml_text = match.group(1)
        body = content[match.end():]
        meta = {}
        for line in yaml_text.splitlines():
            if ':' in line:
                key, val = line.split(':', 1)
                meta[key.strip()] = val.strip()
        return meta, body
    return {}, content

def split_by_headings(content):
    lines = content.splitlines()
    slices = []
    current_slice = []
    current_heading = ("", "")
    heading_pattern = re.compile(r'^(#{1,6})\s+(.+)$')
    
    for line in lines:
        m = heading_pattern.match(line)
        if m:
            if current_slice:
                slices.append((current_heading[0], current_heading[1], '\n'.join(current_slice).strip()))
            level = len(m.group(1))
            title = m.group(2).strip()
            current_heading = (level, title)
            current_slice = [line]
        else:
            current_slice.append(line)
    if current_slice:
        slices.append((current_heading[0], current_heading[1], '\n'.join(current_slice).strip()))
    return slices

def get_chapter_section_from_slice(slice_text):
    lines = slice_text.splitlines()
    heading_pattern = re.compile(r'^(#{1,6})\s+(.+)$')
    h1 = h2 = None
    for line in lines:
        m = heading_pattern.match(line)
        if m:
            lvl = len(m.group(1))
            title = m.group(2).strip()
            if lvl == 1:
                h1 = title
            elif lvl == 2:
                h2 = title
    return h1 or "", h2 or ""

def generate_slice_id(chapter, section, index):
    ch_num = re.search(r'第(\d+)章', chapter)
    sec_num = re.search(r'(\d+\.\d+)', section) or re.search(r'第(\d+)节', section)
    ch_id = ch_num.group(1) if ch_num else "00"
    sec_id = sec_num.group(1).replace('.', '-') if sec_num else "00"
    return f"CH{ch_id}-SEC{sec_id}-SLICE{index:03d}"

def extract_keywords(text):
    keywords = []
    heading_match = re.search(r'^#+\s+(.+)$', text, re.MULTILINE)
    if heading_match:
        words = re.findall(r'[\u4e00-\u9fff]{2,}', heading_match.group(1))
        keywords.extend(words[:3])
    return list(set(keywords))

def detect_calc_type(text):
    calc_types = []
    if '负荷计算' in text or '需要系数' in text or 'Pjs' in text:
        calc_types.append('负荷计算')
    if '短路电流' in text or 'Ik' in text or 'I\'\'' in text:
        calc_types.append('短路电流计算')
    if '电压降' in text or '电压损失' in text or 'Δu' in text:
        calc_types.append('电压降计算')
    if '照度' in text or '利用系数' in text:
        calc_types.append('照度计算')
    return calc_types if calc_types else ["null"]

def extract_formulas(text):
    formulas = []
    
    # 1. LaTeX 块公式 $$ ... $$
    latex_blocks = re.finditer(r'\$\$\s*(.+?)\s*\$\$', text, re.DOTALL)
    for m in latex_blocks:
        expr = m.group(1).strip()
        after = text[m.end():m.end()+800]
        # 参数格式：$U_{\mathrm{m}}$ ——高压电器的最高电压， $\mathrm{kV}$
        param_pattern = r'\$([^\$]+)\$\s*[—\-]\s*([^，。\n]+)(?:[，,]?\s*\$?([^\$]*)\$?)?'
        param_matches = re.findall(param_pattern, after)
        params = []
        for sym, desc, unit in param_matches:
            sym_clean = sym.strip()
            desc_clean = desc.strip()
            unit_clean = unit.strip() if unit else ''
            if not unit_clean:
                unit_match = re.search(r'[（(](.+?)[）)]', desc_clean)
                if unit_match:
                    unit_clean = unit_match.group(1)
            params.append({'symbol': sym_clean, 'name': desc_clean, 'unit': unit_clean})
        if params:
            formulas.append({'expression': expr, 'params': params})
    
    # 2. 兼容加粗公式 **公式**
    bold_matches = re.finditer(r'\*\*(.+?)\*\*', text)
    for m in bold_matches:
        expr = m.group(1).strip()
        after = text[m.end():m.end()+500]
        param_lines = re.findall(r'^-\s*(\w+)\s*[:：]\s*(.+?)(?=\n|$)', after, re.MULTILINE)
        params = []
        for sym, desc in param_lines:
            unit_match = re.search(r'[（(](.+?)[）)]', desc)
            unit = unit_match.group(1) if unit_match else ''
            name = re.sub(r'[（(].*[）)]', '', desc).strip()
            params.append({'symbol': sym, 'name': name, 'unit': unit})
        if expr and params:
            formulas.append({'expression': expr, 'params': params})
    
    return formulas

def extract_tables_flag(text):
    return ('|' in text and '---' in text) or '<table' in text

def extract_image_refs(text):
    pattern = r'!\[.*?\]\((.*?)\)'
    matches = re.findall(pattern, text)
    return [(m, os.path.basename(m)) for m in matches]

def generate_calculation_block(formulas):
    if not formulas:
        return ""
    f = formulas[0]
    params_json = json.dumps(f['params'], ensure_ascii=False, indent=2)
    return f"""
<!-- CALCULATION
{{
  "calc_name": "待补充",
  "formula": "{f['expression']}",
  "parameters": {params_json},
  "preconditions": ["待补充"],
  "example": "待补充"
}}
-->
"""

def generate_slice_header(meta):
    meta_json = json.dumps(meta, ensure_ascii=False, indent=2)
    return f"<!-- KNOWLEDGE_SLICE\n{meta_json}\n-->\n"

# ---------------------------- 表格提取 ----------------------------
def parse_html_table(html_text):
    soup = BeautifulSoup(html_text, 'lxml')
    table = soup.find('table')
    if not table:
        return None
    headers = []
    rows = []
    thead = table.find('thead')
    if thead:
        header_row = thead.find('tr')
        if header_row:
            headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]
    if not headers:
        first_row = table.find('tr')
        if first_row:
            headers = [td.get_text(strip=True) for td in first_row.find_all(['th', 'td'])]
    for tr in table.find_all('tr')[1:] if headers else table.find_all('tr'):
        cells = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
        if cells and len(cells) == len(headers):
            rows.append(cells)
    return {"headers": headers, "rows": rows}

def parse_markdown_table(table_text):
    lines = table_text.strip().splitlines()
    if len(lines) < 2:
        return None
    header_line = lines[0]
    headers = [cell.strip() for cell in header_line.split('|')[1:-1]]
    rows = []
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.split('|')[1:-1]]
        if len(cells) == len(headers):
            rows.append(cells)
    return {"headers": headers, "rows": rows}

def extract_all_tables_from_slices(slices):
    tables = []
    for level, title, slice_text in slices:
        chapter, section = get_chapter_section_from_slice(slice_text)
        # HTML 表格
        html_tables = re.findall(r'<table.*?</table>', slice_text, re.DOTALL)
        for html in html_tables:
            parsed = parse_html_table(html)
            if parsed and parsed['headers']:
                tables.append({
                    "title": title if title else "未命名表格",
                    "chapter": chapter,
                    "section": section,
                    "headers": parsed["headers"],
                    "rows": parsed["rows"],
                    "row_count": len(parsed["rows"])
                })
        # Markdown 表格
        md_table_pattern = r'((?:^\|.*\|$\n?)+)'
        md_matches = re.finditer(md_table_pattern, slice_text, re.MULTILINE)
        for match in md_matches:
            md_text = match.group(1)
            parsed = parse_markdown_table(md_text)
            if parsed and parsed['headers']:
                tables.append({
                    "title": title if title else "未命名表格",
                    "chapter": chapter,
                    "section": section,
                    "headers": parsed["headers"],
                    "rows": parsed["rows"],
                    "row_count": len(parsed["rows"])
                })
    return tables

def convert_tables_to_rules(tables):
    rules = []
    for tbl in tables:
        table_type = "parameter"
        title_lower = tbl["title"].lower()
        headers_lower = [h.lower() for h in tbl["headers"]]
        if any(kw in title_lower for kw in ["系数", "需要", "利用", "同时", "校正"]):
            table_type = "coefficient"
        elif any(kw in "".join(headers_lower) for kw in ["需要系数", "功率因数", "cosφ", "kx"]):
            table_type = "coefficient"
        rule_entry = {
            "table_name": tbl["title"],
            "chapter": tbl["chapter"],
            "section": tbl["section"],
            "table_type": table_type,
            "headers": tbl["headers"],
            "data": []
        }
        for row in tbl["rows"]:
            row_dict = {}
            for i, header in enumerate(tbl["headers"]):
                if i < len(row):
                    row_dict[header] = row[i]
                else:
                    row_dict[header] = ""
            rule_entry["data"].append(row_dict)
        rules.append(rule_entry)
    return rules

# ---------------------------- AI 增强 ----------------------------
def call_llm(prompt: str) -> dict | None:
    if not API_KEY or not ENDPOINT_ID:
        return None
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"}
    payload = {
        "model": ENDPOINT_ID,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "response_format": {"type": "json_object"}
    }
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        content = response.json()['choices'][0]['message']['content']
        json_str = re.sub(r'```json\s*|\s*```', '', content).strip()
        return json.loads(json_str)
    except Exception as e:
        print(f"  ⚠️ API 调用失败: {e}")
        return None

def enhance_calculation_block(slice_content: str) -> str:
    calc_pattern = r'(<!-- CALCULATION\s*)(\{.*?\})(\s*-->)'
    match = re.search(calc_pattern, slice_content, re.DOTALL)
    if not match:
        return slice_content
    try:
        calc_data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return slice_content
    if calc_data.get("calc_name") != "待补充":
        return slice_content
    prompt = f"""你是一个电气工程设计专家。请分析以下上下文中的计算公式，并提取或推断其专业信息。

上下文内容：
{slice_content[:3000]}...

公式表达式：{calc_data.get('formula', '')}
公式参数：{json.dumps(calc_data.get('parameters', []), ensure_ascii=False)}

请以JSON格式返回：
{{
  "calc_name": "公式的专业名称",
  "preconditions": ["适用条件1", "适用条件2"],
  "example": "一个简单的计算示例"
}}"""
    llm_result = call_llm(prompt)
    if not llm_result:
        return slice_content
    calc_data["calc_name"] = llm_result.get("calc_name", "待补充")
    calc_data["preconditions"] = llm_result.get("preconditions", ["待补充"])
    calc_data["example"] = llm_result.get("example", "待补充")
    new_calc_json = json.dumps(calc_data, ensure_ascii=False, indent=2)
    new_calc_block = f"<!-- CALCULATION\n{new_calc_json}\n-->"
    return slice_content.replace(match.group(0), new_calc_block, 1)

# ---------------------------- 主流程 ----------------------------
def main():
    input_dir = Path(INPUT_DIR)
    if not input_dir.is_dir():
        print(f"错误：输入路径 {input_dir} 不是文件夹")
        return
    md_path = input_dir / "full.md"
    if not md_path.exists():
        print(f"错误：找不到 {md_path}")
        return
    output_dir = Path(OUTPUT_DIR) if OUTPUT_DIR else input_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    output_kb = output_dir / OUTPUT_KB_NAME
    output_meta = output_dir / OUTPUT_META_NAME
    output_tables = output_dir / OUTPUT_TABLES_NAME

    print("="*60)
    print("电气设计手册转换工具（完整版）")
    print("="*60)
    with open(md_path, 'r', encoding='utf-8') as f:
        full_content = f.read()
    yaml_meta, body = extract_yaml_front_matter(full_content)
    slices = split_by_headings(body)
    print(f"按标题自动切片，共 {len(slices)} 个切片")

    # 提取表格
    print("正在提取表格（支持 HTML 和 Markdown）...")
    all_tables = extract_all_tables_from_slices(slices)
    print(f"共提取到 {len(all_tables)} 个表格")
    rules = convert_tables_to_rules(all_tables)
    with open(output_tables, 'w', encoding='utf-8') as f:
        json.dump(rules, f, ensure_ascii=False, indent=2)
    print(f"✅ 表格规则库已保存：{output_tables}")

    # 处理切片
    kb_lines = []
    all_slices_metadata = []
    global_title = yaml_meta.get('title', '电气设计手册')
    global_version = yaml_meta.get('version', '1.0')
    global_source = yaml_meta.get('source', '')
    global_author = yaml_meta.get('author', '')

    kb_lines.append("---")
    kb_lines.append(f"title: {global_title}")
    kb_lines.append(f"version: {global_version}")
    kb_lines.append(f"total_slices: {len(slices)}")
    kb_lines.append("---\n")

    for idx, (level, heading, slice_text) in enumerate(slices, start=1):
        chapter, section = get_chapter_section_from_slice(slice_text)
        slice_id = generate_slice_id(chapter, section, idx)
        keywords = extract_keywords(slice_text)
        calc_types = detect_calc_type(slice_text)
        has_formula = bool(extract_formulas(slice_text))
        has_table = extract_tables_flag(slice_text)
        images = extract_image_refs(slice_text)

        meta = {
            "slice_id": slice_id,
            "chapter": chapter,
            "section": section,
            "title": heading,
            "keywords": keywords,
            "calc_type": calc_types,
            "has_formula": has_formula,
            "has_table": has_table,
            "has_image": len(images) > 0,
            "images": [img[1] for img in images]
        }
        export_meta = {
            "slice_id": slice_id,
            "global_title": global_title,
            "global_version": global_version,
            "global_source": global_source,
            "global_author": global_author,
            **meta
        }
        all_slices_metadata.append(export_meta)

        header = generate_slice_header(meta)
        formulas = extract_formulas(slice_text)
        calc_block = generate_calculation_block(formulas)
        final_slice = header + slice_text + calc_block + "\n$$$\n"
        kb_lines.append(final_slice)

    # AI 增强（可选）
    if ENABLE_AI_ENHANCE and API_KEY:
        print("开始 AI 增强公式元数据...")
        enhanced = []
        for i, slice_content in enumerate(kb_lines[5:], start=1):
            if '<!-- CALCULATION' in slice_content:
                print(f"  处理切片 {i}")
                enhanced.append(enhance_calculation_block(slice_content))
                time.sleep(REQUEST_DELAY)
            else:
                enhanced.append(slice_content)
        kb_lines = kb_lines[:5] + enhanced

    # 写入文件
    with open(output_kb, 'w', encoding='utf-8') as f:
        f.write('\n'.join(kb_lines))
    print(f"✅ 知识库文件：{output_kb}")
    with open(output_meta, 'w', encoding='utf-8') as f:
        json.dump(all_slices_metadata, f, ensure_ascii=False, indent=2)
    print(f"✅ 元数据文件：{output_meta}")
    print("\n🎉 全部完成！")

if __name__ == "__main__":
    main()