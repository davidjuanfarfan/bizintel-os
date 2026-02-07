from pathlib import Path
import re

import cv2
import pandas as pd
import pytesseract

IMG_PATH = Path("data/raw/tabla.png")
OUT_CSV = Path("data/staging/transactions.csv")
TESSERACT_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}(?:/\d{2,4})?$")
MONEY_RE = re.compile(r"^\$?\d{1,3}(?:,\d{3})*(?:\.\d{2})$")
INT_RE = re.compile(r"^\d+$")


def preprocess(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    thr = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return thr


def find_header_y(df_words: pd.DataFrame) -> float:
    dfw = df_words.copy()
    dfw["text"] = dfw["text"].astype(str).str.strip()
    dfw = dfw[dfw["text"] != ""]

    grp = dfw.groupby(["block_num", "par_num", "line_num"])
    for _, g in grp:
        words = " ".join(g["text"].tolist()).lower()
        if ("date" in words and "description" in words and "debit" in words
                and "credit" in words and "balance" in words):
            return float(g["top"].min())
    raise RuntimeError("No pude detectar headers (Date/Description/Debit/Credit/Balance).")


def norm_money(t: str) -> str:
    return t.replace("$", "").replace(",", "")


def merge_split_decimals(tokens):
    out = []
    i = 0
    while i < len(tokens):
        a = tokens[i]
        if MONEY_RE.match(a):
            out.append(a)
            i += 1
            continue
        if INT_RE.match(a) and i + 1 < len(tokens) and INT_RE.match(tokens[i + 1]) and len(tokens[i + 1]) == 2:
            out.append(f"{a}.{tokens[i+1]}")
            i += 2
            continue
        out.append(a)
        i += 1
    return out


def pick_monies(tokens):
    return [norm_money(t) for t in tokens if MONEY_RE.match(t)]


def safe_float(x: str) -> float | None:
    try:
        return float(x)
    except Exception:
        return None


def main():
    if not IMG_PATH.exists():
        raise FileNotFoundError(f"No existe: {IMG_PATH}")

    pytesseract.pytesseract.tesseract_cmd = TESSERACT_EXE

    img = cv2.imread(str(IMG_PATH))
    proc = preprocess(img)

    df = pytesseract.image_to_data(
        proc,
        output_type=pytesseract.Output.DATAFRAME,
        config="--oem 3 --psm 6",
    )
    df = df.dropna(subset=["text"])
    df["text"] = df["text"].astype(str).str.strip()
    df = df[df["text"] != ""]
    df = df[df["conf"].astype(float) > 0]

    header_y = find_header_y(df)
    below = df[df["top"].astype(float) > header_y + 5].copy()

    rows = []
    grp = below.groupby(["block_num", "par_num", "line_num"])
    for _, g in grp:
        g = g.sort_values("left")
        tokens = g["text"].astype(str).tolist()
        if not tokens:
            continue

        date = tokens[0]
        if not DATE_RE.match(date):
            continue

        rest = merge_split_decimals(tokens[1:])
        monies = pick_monies(rest)
        if not monies:
            continue

        balance = monies[-1]
        debit = ""
        credit = ""

        monies_before = monies[:-1]
        if len(monies_before) == 1:
            if any("CREDIT" in t.upper() for t in rest):
                credit = monies_before[0]
            else:
                debit = monies_before[0]
        elif len(monies_before) >= 2:
            debit = monies_before[0]
            credit = monies_before[1]

        is_credit_line = any("CREDIT" in t.upper() for t in rest)
        if is_credit_line and credit == "" and debit == "" and balance != "":
            credit = balance
            balance = ""

        first_money_idx = None
        for idx, t in enumerate(rest):
            if MONEY_RE.match(t):
                first_money_idx = idx
                break

        desc_tokens = rest[:first_money_idx] if first_money_idx is not None else rest
        description = " ".join(desc_tokens).replace(",", " ").strip()

        rows.append([date, description, debit, credit, balance])

    out_df = pd.DataFrame(rows, columns=["date", "description", "debit", "credit", "balance"])

    # ---- Inferir balances + FIX withdrawals
    prev_balance = None
    fixed = []
    for _, r in out_df.iterrows():
        desc = str(r["description"]).upper()

        debit_f = safe_float(str(r["debit"])) if r["debit"] else None
        credit_f = safe_float(str(r["credit"])) if r["credit"] else None
        bal_f = safe_float(str(r["balance"])) if r["balance"] else None

        if prev_balance is None and bal_f is not None:
            prev_balance = bal_f

        # FIX: si es retiro (ATM/WITHDRAWAL) y debit vacío pero balance tiene monto,
        # ese monto es debit; el balance real se infiere.
        if ("WITHDRAWAL" in desc or "ATM" in desc) and debit_f is None and bal_f is not None:
            debit_f = bal_f
            r["debit"] = f"{debit_f:.2f}"
            r["balance"] = ""
            bal_f = None

        if bal_f is None and prev_balance is not None:
            if credit_f is not None:
                bal_f = prev_balance + credit_f
                r["balance"] = f"{bal_f:.2f}"
            elif debit_f is not None:
                bal_f = prev_balance - debit_f
                r["balance"] = f"{bal_f:.2f}"

        if bal_f is not None:
            prev_balance = bal_f

        fixed.append(r)

    out_df = pd.DataFrame(fixed, columns=["date", "description", "debit", "credit", "balance"])

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(OUT_CSV, index=False)

    print("OK ->", OUT_CSV)
    print("Rows:", len(out_df))
    print(out_df.head(14).to_string(index=False))


if __name__ == "__main__":
    main()
