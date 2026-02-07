from pathlib import Path
import re
from datetime import datetime

IN_TX = Path("data/staging/tabla_ocr.txt")
OUT_CSV = Path("data/staging/transactions.csv")


def normalize(s: str) -> str:
    s = s.replace("$", "")

    # "78158" (sin separador) -> "781.58" si termina en 2 dígitos y antes hay >=1 dígito
    s = re.sub(r"\b(\d{2,})(\d{2})\b", r"\1.\2", s)

    # "763 01" -> "763.01"
    s = re.sub(r"(\d)\s+(\d{2})(?!\d)", r"\1.\2", s)

    # "763,01" -> "763.01"
    s = re.sub(r"(\d),(\d{2})(?!\d)", r"\1.\2", s)

    # quita separador de miles: "1,876.02" -> "1876.02"
    s = re.sub(r"(\d),(?=\d{3}\b)", r"\1", s)

    return s


def to_iso_date(s: str) -> str:
    """
    Convierte:
      - MM/DD -> YYYY-MM-DD (año actual)
      - MM/DD/YY o MM/DD/YYYY -> YYYY-MM-DD
    """
    s = s.strip()
    year_now = datetime.utcnow().year

    # MM/DD
    if re.fullmatch(r"\d{1,2}/\d{1,2}", s):
        mm, dd = s.split("/")
        dt = datetime(year_now, int(mm), int(dd))
        return dt.strftime("%Y-%m-%d")

    # MM/DD/YY o MM/DD/YYYY
    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{2,4}", s):
        mm, dd, yy = s.split("/")
        if len(yy) == 2:
            yy = "20" + yy  # 25 -> 2025
        dt = datetime(int(yy), int(mm), int(dd))
        return dt.strftime("%Y-%m-%d")

    # si no matchea, lo devolvemos igual
    return s


def main():
    text = IN_TX.read_text(encoding="utf-8", errors="ignore")

    m = re.search(r"Account Transactions.*", text, flags=re.IGNORECASE)
    block = text[m.start():] if m else text
    lines = [l.strip() for l in block.splitlines() if l.strip()]

    rows = []
    date_re = re.compile(r"^(\d{1,2}/\d{1,2}(?:/\d{2,4})?)\s+(.*)$")
    money_re = re.compile(r"\b\d+\.\d{2}\b")  # solo valores con centavos

    for line in lines:
        mm = date_re.match(line)
        if not mm:
            continue

        raw_date = mm.group(1)
        date = to_iso_date(raw_date)

        rest = normalize(mm.group(2))
        monies = money_re.findall(rest)

        debit = credit = balance = ""
        desc = rest

        if len(monies) >= 2:
            balance = monies[-1]
            before_balance = rest[: rest.rfind(balance)].strip()
            monies2 = money_re.findall(before_balance)

            if len(monies2) >= 2:
                debit, credit = monies2[-2], monies2[-1]
                cut = before_balance.rfind(debit)
                desc = before_balance[:cut].strip()
            elif len(monies2) == 1:
                debit = monies2[0]
                cut = before_balance.rfind(debit)
                desc = before_balance[:cut].strip()
            else:
                desc = before_balance.strip()

        desc = desc.replace(",", " ")
        desc = re.sub(r"\s+", " ", desc).strip()

        rows.append([date, desc, debit, credit, balance])

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUT_CSV.write_text("date,description,debit,credit,balance\n", encoding="utf-8")
    with OUT_CSV.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(",".join(r) + "\n")

    print("Parsed rows:", len(rows))
    print("CSV ->", OUT_CSV)


if __name__ == "__main__":
    main()
