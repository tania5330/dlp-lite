import io

import pandas as pd


def extract_spreadsheet(content: bytes, filename: str = "") -> str:
    if filename.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
    else:
        df = pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False)
    return df.to_csv(index=False)
