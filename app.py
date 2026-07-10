"""
Free barcode + care-label reading microservice.

POST a file to /scan (multipart/form-data, field name "file").
Accepts PDFs, and also plain images (jpg/png/heic) as a fallback.

Returns JSON:
{
  "pages": [
    {
      "page": 1,
      "barcodes": [{"type": "EAN13", "data": "5901234123457"}, ...],
      "ocr_text": "80% Cotton 20% Polyester\nMade in Portugal\nSize M"
    },
    ...
  ]
}

Deploy for free on Render.com, Railway, or Fly.io (all have a free web-service tier).
"""

from flask import Flask, request, jsonify
from pyzbar.pyzbar import decode as decode_barcodes
from PIL import Image
import pytesseract
import fitz  # PyMuPDF
import io

# HEIC/HEIF support (iPhone photos) is optional — only needed if you're not
# using PDFs. If the package isn't installed, we just skip HEIC support
# instead of crashing the whole service.
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

app = Flask(__name__)

# Zoom factor when rasterizing PDF pages to images. Higher = sharper barcode/OCR
# reads but slower and more memory. 3.0 ≈ 216 DPI, usually enough for standard labels.
PDF_RENDER_ZOOM = 3.0


def process_image(img: Image.Image) -> dict:
    """Run barcode decoding + OCR on a single PIL image."""
    img = img.convert("RGB")

    barcodes = decode_barcodes(img)
    barcode_results = [
        {"type": b.type, "data": b.data.decode("utf-8", errors="replace")}
        for b in barcodes
    ]

    ocr_text = pytesseract.image_to_string(img).strip()

    return {"barcodes": barcode_results, "ocr_text": ocr_text}


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/scan", methods=["POST"])
def scan():
    if "file" not in request.files:
        return jsonify({"error": "no file field in form-data (expected key 'file')"}), 400

    file = request.files["file"]
    raw = file.read()
    filename = (file.filename or "").lower()

    is_pdf = filename.endswith(".pdf") or raw[:4] == b"%PDF"

    try:
        if is_pdf:
            pages = []
            doc = fitz.open(stream=raw, filetype="pdf")
            matrix = fitz.Matrix(PDF_RENDER_ZOOM, PDF_RENDER_ZOOM)
            for i, page in enumerate(doc, start=1):
                pixmap = page.get_pixmap(matrix=matrix)
                img = Image.open(io.BytesIO(pixmap.tobytes("png")))
                result = process_image(img)
                result["page"] = i
                pages.append(result)
            doc.close()
        else:
            img = Image.open(io.BytesIO(raw))
            result = process_image(img)
            result["page"] = 1
            pages = [result]
    except Exception as e:
        return jsonify({"error": f"could not read file: {e}"}), 400

    return jsonify({"pages": pages})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
