"""
Free barcode + care-label reading microservice.

POST an image to /scan (multipart/form-data, field name "file")
Returns JSON:
{
  "barcodes": [{"type": "EAN13", "data": "5901234123457"}, ...],
  "ocr_text": "80% Cotton 20% Polyester\nMade in Portugal\nSize M"
}

Deploy for free on Render.com, Railway, or Fly.io (all have a free web-service tier).
"""

from flask import Flask, request, jsonify
from pyzbar.pyzbar import decode as decode_barcodes
from PIL import Image
import pytesseract
import io

app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/scan", methods=["POST"])
def scan():
    if "file" not in request.files:
        return jsonify({"error": "no file field in form-data (expected key 'file')"}), 400

    file = request.files["file"]

    try:
        img = Image.open(io.BytesIO(file.read()))
        img = img.convert("RGB")
    except Exception as e:
        return jsonify({"error": f"could not read image: {e}"}), 400

    # --- Barcode decoding (EAN-13, UPC, Code128, QR, etc.) ---
    barcodes = decode_barcodes(img)
    barcode_results = [
        {"type": b.type, "data": b.data.decode("utf-8", errors="replace")}
        for b in barcodes
    ]

    # --- OCR for the printed care-label text (fabric %, size, origin) ---
    ocr_text = pytesseract.image_to_string(img)

    return jsonify({
        "barcodes": barcode_results,
        "ocr_text": ocr_text.strip()
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
