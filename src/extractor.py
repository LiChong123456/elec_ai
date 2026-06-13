# src/extractor.py
import pandas as pd
import easyocr
import cv2
import numpy as np


# ==================== TableExtractor ====================
class TableExtractor:
    def __init__(self, use_gpu=False):
        self.reader = None
        self.use_gpu = use_gpu

    def _init_reader(self):
        if self.reader is None:
            self.reader = easyocr.Reader(['ch_sim', 'en'], gpu=self.use_gpu)

    def extract_from_image(self, image_path: str) -> pd.DataFrame:
        self._init_reader()
        results = self.reader.readtext(image_path, detail=1)
        if not results:
            raise ValueError("未在图片中检测到任何文字")
        results.sort(key=lambda x: (x[0][0][1], x[0][0][0]))
        rows, current_row, last_y = [], [], -1
        y_threshold = 15
        for (bbox, text, conf) in results:
            y_center = (bbox[0][1] + bbox[2][1]) / 2
            if last_y == -1 or abs(y_center - last_y) > y_threshold:
                if current_row:
                    rows.append(current_row)
                current_row = [text]
                last_y = y_center
            else:
                current_row.append(text)
        if current_row:
            rows.append(current_row)
        if len(rows) >= 2:
            df = pd.DataFrame(rows[1:], columns=rows[0])
        elif len(rows) == 1:
            df = pd.DataFrame(rows)
        else:
            df = pd.DataFrame()
        return df

    def extract_from_excel(self, excel_path: str, sheet_name=0) -> pd.DataFrame:
        return pd.read_excel(excel_path, sheet_name=sheet_name, header=0)

    def extract(self, file_path: str) -> pd.DataFrame:
        ext = file_path.lower().split('.')[-1]
        if ext in ['xlsx', 'xls']:
            return self.extract_from_excel(file_path)
        else:
            return self.extract_from_image(file_path)
