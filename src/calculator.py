# src/calculator.py
import pandas as pd
import numpy as np


# ==================== ElectricalLoadCalculator ====================
class ElectricalLoadCalculator:
    def __init__(self, voltage_kv: float = 0.38):
        self.voltage_kv = voltage_kv

    def _calculate_tan_phi(self, cos_phi: float) -> float:
        if cos_phi <= 0 or cos_phi > 1:
            return 0.0
        return np.sqrt(1 - cos_phi**2) / cos_phi

    def calculate_single_group(self, df: pd.DataFrame) -> dict:
        df = df.copy()
        df["calc_power_kw"] = (
            df["rated_power_kw"] * df["quantity"] * df["demand_factor"] / df["efficiency"]
        )
        total_pc = df["calc_power_kw"].sum()
        df["tan_phi"] = df["power_factor"].apply(self._calculate_tan_phi)
        total_qc = (df["calc_power_kw"] * df["tan_phi"]).sum()
        total_sc = np.sqrt(total_pc**2 + total_qc**2)
        total_ic = total_sc / (np.sqrt(3) * self.voltage_kv)
        return {
            "total_active_power_kw": round(total_pc, 2),
            "total_reactive_power_kvar": round(total_qc, 2),
            "total_apparent_power_kva": round(total_sc, 2),
            "total_current_a": round(total_ic, 2),
            "device_count": len(df),
            "voltage_kv": self.voltage_kv
        }

    def generate_load_report(self, df: pd.DataFrame) -> dict:
        if "location" in df.columns and df["location"].notna().any():
            location_summary = []
            for loc, group in df.groupby("location"):
                calc = self.calculate_single_group(group)
                calc["location"] = loc
                location_summary.append(calc)
            location_df = pd.DataFrame(location_summary)
        else:
            location_df = pd.DataFrame()
        overall = self.calculate_single_group(df)
        detail_df = df.copy()
        detail_df["calc_power_kw"] = (
            detail_df["rated_power_kw"] * detail_df["quantity"] * detail_df["demand_factor"] / detail_df["efficiency"]
        )
        detail_df["reactive_power_kvar"] = (
            detail_df["calc_power_kw"] * detail_df["power_factor"].apply(self._calculate_tan_phi)
        )
        return {
            "overall_summary": overall,
            "location_summary": location_df,
            "device_details": detail_df
        }
     