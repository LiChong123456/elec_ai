import ezdxf
from ezdxf import const
import json
import os
from pathlib import Path
from typing import List, Dict, Any, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def parse_dxf_to_electrical_json(dxf_path: str) -> Dict[str, Any]:
    """
    解析电气专业DXF文件，提取所有审核所需数据。
    返回结构化字典，可直接用于规则审核和连接拓扑还原。
    """
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    data: Dict[str, Any] = {
        "file": os.path.basename(dxf_path),
        "layers": [],
        "blocks": [],
        "texts": [],
        "lines": [],
        "circles": [],
        "arcs": [],
        "dimensions": [],
        "tables": [],
        "xrefs_warning": []
    }

    for layer in doc.layers:
        data["layers"].append({
            "name": layer.dxf.name,
            "color": layer.dxf.color,
            "linetype": layer.dxf.linetype,
            "is_off": layer.is_off(),
            "is_frozen": layer.is_frozen(),
            "plot": layer.dxf.plot
        })

    block_record_map = {}
    for block_record in doc.block_records:
        if not block_record.is_any_layout:
            block_record_map[block_record.dxf.name.upper()] = block_record

    for e in msp.query("INSERT"):
        block_name = e.dxf.name.upper().strip()
        attrs_dict = {}
        dynamic_flag = False

        if hasattr(e, 'attribs'):
            for att in e.attribs:
                tag = att.dxf.tag.strip() if att.dxf.tag else ""
                text = att.dxf.text.strip() if att.dxf.text else ""
                attrs_dict[tag] = {
                    "value": text,
                    "invisible": att.dxf.invisible if att.dxf.hasattr('invisible') else False
                }

        if block_name.startswith("*U") or block_name.startswith("*T"):
            dynamic_flag = True
        else:
            br = block_record_map.get(block_name)
            if br and br.dxf.hasattr('block_scaling'):
                dynamic_flag = br.dxf.block_scaling

        if block_name in block_record_map:
            br = block_record_map[block_name]
            if not br.is_any_layout and not br.is_xref:
                try:
                    block_layout = br.block
                    for attdef in block_layout.query("ATTDEF"):
                        tag_def = attdef.dxf.tag.strip()
                        if tag_def and tag_def not in attrs_dict:
                            default_val = attdef.dxf.text.strip() if attdef.dxf.text else ""
                            attrs_dict[tag_def] = {
                                "value": default_val,
                                "invisible": attdef.dxf.invisible if attdef.dxf.hasattr('invisible') else False
                            }
                except Exception:
                    pass

        data["blocks"].append({
            "name": block_name,
            "position": (e.dxf.insert.x, e.dxf.insert.y),
            "layer": e.dxf.layer,
            "rotation": e.dxf.rotation,
            "scale": (e.dxf.xscale, e.dxf.yscale, e.dxf.zscale),
            "attrs": attrs_dict,
            "dynamic": dynamic_flag
        })

    for e in msp.query("TEXT MTEXT"):
        text_val = ""
        if e.dxftype() == "MTEXT":
            text_val = e.plain_text()
        else:
            text_val = e.dxf.text
        data["texts"].append({
            "value": text_val.strip() if text_val else "",
            "position": (e.dxf.insert.x, e.dxf.insert.y),
            "layer": e.dxf.layer,
            "height": e.dxf.height if e.dxftype() == "TEXT" else 0.0,
            "rotation": e.dxf.rotation if e.dxftype() == "TEXT" else 0.0,
            "type": e.dxftype()
        })

    for e in msp.query("LINE"):
        data["lines"].append({
            "type": "LINE",
            "start": (e.dxf.start.x, e.dxf.start.y),
            "end": (e.dxf.end.x, e.dxf.end.y),
            "layer": e.dxf.layer
        })

    for e in msp.query("LWPOLYLINE"):
        pts = [(p.x, p.y) for p in e.get_points()]
        data["lines"].append({
            "type": "LWPOLYLINE",
            "points": pts,
            "layer": e.dxf.layer,
            "is_closed": e.closed
        })

    for e in msp.query("CIRCLE"):
        data["circles"].append({
            "center": (e.dxf.center.x, e.dxf.center.y),
            "radius": e.dxf.radius,
            "layer": e.dxf.layer
        })

    for e in msp.query("ARC"):
        data["arcs"].append({
            "center": (e.dxf.center.x, e.dxf.center.y),
            "radius": e.dxf.radius,
            "start_angle": e.dxf.start_angle,
            "end_angle": e.dxf.end_angle,
            "layer": e.dxf.layer
        })

    for e in msp.query("DIMENSION"):
        dim_type = e.dxftype()
        text = ""
        measurement = 0.0
        try:
            text = e.dxf.text.strip() if e.dxf.hasattr('text') and e.dxf.text else ""
        except Exception:
            pass
        try:
            measurement = e.dxf.measurement if e.dxf.hasattr('measurement') else 0.0
        except Exception:
            pass
        def_point = (0, 0)
        if hasattr(e, 'dxf') and e.dxf.hasattr('defpoint'):
            def_point = (e.dxf.defpoint.x, e.dxf.defpoint.y)
        data["dimensions"].append({
            "type": dim_type,
            "text": text,
            "measurement": measurement,
            "layer": e.dxf.layer,
            "defpoint": def_point
        })

    for e in msp.query("ACAD_TABLE"):
        table_data = {"layer": e.dxf.layer, "position": (e.dxf.insert.x, e.dxf.insert.y), "rows": []}
        for row in range(e.rows):
            row_data = []
            for col in range(e.cols):
                cell = e.cell(row, col)
                row_data.append(cell.plain_text() if cell else "")
            table_data["rows"].append(row_data)
        data["tables"].append(table_data)

    for br in doc.block_records:
        if br.is_xref and not br.is_layout:
            data["xrefs_warning"].append({
                "name": br.dxf.name,
                "path": br.dxf.path if br.dxf.hasattr('path') else ""
            })

    return data


if __name__ == "__main__":
    dxf_dir = PROJECT_ROOT / "output" / "output_dxf"
    output_json = []
    for dxf in dxf_dir.glob("*.dxf"):
        print(f"Processing {dxf.name}...")
        elec_data = parse_dxf_to_electrical_json(str(dxf))
        output_json.append(elec_data)

    output_path = PROJECT_ROOT / "output" / "parsed_data.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_json, f, ensure_ascii=False, indent=2)
    print(f"Done. Output saved to {output_path}")
