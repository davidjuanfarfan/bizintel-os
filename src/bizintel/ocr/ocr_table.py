from pathlib import Path
import cv2
import pytesseract

IMG_PATH = Path("data/raw/tabla.png")
TESSERACT_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def preprocess(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    thr = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return thr


def main():
    if not IMG_PATH.exists():
        raise FileNotFoundError(f"No existe: {IMG_PATH}")

    pytesseract.pytesseract.tesseract_cmd = TESSERACT_EXE

    img = cv2.imread(str(IMG_PATH))
    if img is None:
        raise RuntimeError("No pude leer la imagen.")

    proc = preprocess(img)
    config = "--oem 3 --psm 6"
    text = pytesseract.image_to_string(proc, config=config)

    out = Path("data/staging")
    out.mkdir(parents=True, exist_ok=True)
    out_txt = out / "tabla_ocr.txt"
    out_txt.write_text(text, encoding="utf-8", errors="ignore")

    print("OCR OK ->", out_txt)
    print("=== PREVIEW (primeros 20 renglones) ===")
    lines = [l for l in text.splitlines() if l.strip()]
    for i, line in enumerate(lines[:20], start=1):
        print(f"{i:02d} | {line}")


if __name__ == "__main__":
    main()
