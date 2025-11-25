from django.shortcuts import render
from .forms import SoilDataForm
from PIL import Image
import pytesseract
import io
from pdf2image import convert_from_bytes
import re
from django.contrib.auth.decorators import login_required

# Correct Tesseract Path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# ------------- OCR IMAGE EXTRACTOR -------------
def extract_text_from_image_file(file_bytes):
    image = Image.open(io.BytesIO(file_bytes))
    if image.mode != "RGB":
        image = image.convert("RGB")
    return pytesseract.image_to_string(
    image,
    config="--psm 6 -c tessedit_char_blacklist=/\\"
)



# ------------- OCR PDF EXTRACTOR -------------
def extract_text_from_pdf_file(file_bytes):
    text = ""
    try:
        images = convert_from_bytes(file_bytes, dpi=200)
        for i, img in enumerate(images):
            text_page = pytesseract.image_to_string(
                img,
                config="--psm 6 -c tessedit_char_blacklist=/\\"
            )
            text += f"\n--- Page {i+1} ---\n{text_page}"
    except Exception as e:
        print("PDF OCR Error:", e)
    return text

   

# ------------- VALUE PARSER FROM OCR TEXT -------------
def parse_values_from_text(text):
    if not text:
        return {}

    text = text.lower().replace(" ", "")

    def get(pattern):
        m = re.search(pattern, text)
        return float(m.group(1)) if m else None

    return {
        "pH": get(r"ph[:=]?([0-9]+(?:\.[0-9]+)?)"),
        "nitrogen": get(r"(?:n|nitrogen)[:=]?([0-9]+(?:\.[0-9]+)?)"),
        "phosphorus": get(r"(?:p|phosphorus)[:=]?([0-9]+(?:\.[0-9]+)?)"),
        "potassium": get(r"(?:k|potassium)[:=]?([0-9]+(?:\.[0-9]+)?)"),
    }


# ------------- MAIN VIEW (FORM + OCR + RESULT) -------------
@login_required(login_url="/accounts/login/")
def index(request):
    extracted = {}

    if request.method == "POST":
        form = SoilDataForm(request.POST, request.FILES)

        if form.is_valid():

            data = {
                "pH": form.cleaned_data.get("pH"),
                "nitrogen": form.cleaned_data.get("nitrogen"),
                "phosphorus": form.cleaned_data.get("phosphorus"),
                "potassium": form.cleaned_data.get("potassium"),
            }

            uploaded = form.cleaned_data.get("report_file")

            if uploaded:
                file_bytes = uploaded.read()
                filename = uploaded.name.lower()

                try:
                    if filename.endswith(".pdf"):
                        text = extract_text_from_pdf_file(file_bytes)
                    else:
                        text = extract_text_from_image_file(file_bytes)
                except Exception as e:
                    print("OCR Error:", e)
                    text = ""

                parsed = parse_values_from_text(text)

                for k, v in parsed.items():
                    if v is not None and (data.get(k) in [None, ""]):
                        data[k] = v

                extracted = {"raw_text": text, "parsed": parsed}

            # Recommendations
            recommendations = []
            crop_suggestions = []

            def safe(x):
                try:
                    return float(x)
                except:
                    return None

            ph = safe(data.get("pH"))
            n = safe(data.get("nitrogen"))
            p = safe(data.get("phosphorus"))
            k = safe(data.get("potassium"))

            # pH Logic
            if ph is None:
                recommendations.append("pH missing")
            else:
                if ph < 5.5:
                    recommendations.append("Soil acidic → Add lime")
                    crop_suggestions += ["Potato", "Sweet Potato", "Groundnut", "Tomato"]
                elif ph > 7.5:
                    recommendations.append("Soil alkaline → Add organic compost")
                    crop_suggestions += ["Barley", "Beetroot", "Millet", "Pulses"]
                else:
                    recommendations.append("pH level good")
                    crop_suggestions += [
                        "Wheat", "Rice", "Maize", "Sugarcane",
                        "Cotton", "Mustard", "Onion"
                    ]

            # Nitrogen
            if n is None:
                recommendations.append("Nitrogen missing")
            elif n < 10:
                recommendations.append("Nitrogen low → Add Urea (30–40 kg/acre)")
            else:
                recommendations.append("Nitrogen level good")

            # Phosphorus
            if p is None:
                recommendations.append("Phosphorus missing")
            elif p < 10:
                recommendations.append("P low → Add DAP (20–25 kg/acre)")
            else:
                recommendations.append("Phosphorus level good")

            # Potassium
            if k is None:
                recommendations.append("Potassium missing")
            elif k < 10:
                recommendations.append("K low → Add MOP (20–25 kg/acre)")
            else:
                recommendations.append("Potassium level good")

            # Fertilizer Info
            fertilizer_info = {
                "Nitrogen (N)": {
                    "status": "Low" if n is not None and n < 10 else "Good",
                    "fertilizer": "Urea",
                    "quantity": "30–40 kg/acre" if n is not None and n < 10 else "-",
                },
                "Phosphorus (P)": {
                    "status": "Low" if p is not None and p < 10 else "Good",
                    "fertilizer": "DAP",
                    "quantity": "20–25 kg/acre" if p is not None and p < 10 else "-",
                },
                "Potassium (K)": {
                    "status": "Low" if k is not None and k < 10 else "Good",
                    "fertilizer": "MOP",
                    "quantity": "20–25 kg/acre" if k is not None and k < 10 else "-",
                },
                "pH": {
                    "status": (
                        "Low" if ph is not None and ph < 5.5 else
                        "High" if ph is not None and ph > 7.5 else
                        "Good"
                    ),
                    "fertilizer": "Lime / Compost",
                    "quantity": (
                        "Add Lime" if ph is not None and ph < 5.5 else
                        "Add Organic Compost" if ph is not None and ph > 7.5 else "-"
                    ),
                },
            }

            # Soil Score
            soil_score = 0
            if ph is not None:
                if 6.0 <= ph <= 7.0:
                    soil_score += 3
                elif 5.5 <= ph <= 7.5:
                    soil_score += 2
                else:
                    soil_score += 1
            if n is not None:
                if n >= 10:
                    soil_score += 3
                elif n >= 5:
                    soil_score += 2
                else:
                    soil_score += 1
            if p is not None:
                if p >= 10:
                    soil_score += 2
                else:
                    soil_score += 1
            if k is not None:
                if k >= 10:
                    soil_score += 2
                else:
                    soil_score += 1

            soil_category = "Good" if soil_score >= 7 else "Moderate" if soil_score >= 4 else "Poor"

            return render(
                request,
                "soilapp/result.html",
                {
                    "data": data,
                    "recommendations": recommendations,
                    "crop_suggestions": crop_suggestions,
                    "fertilizer_info": fertilizer_info,
                    "soil_score": soil_score,
                    "soil_category": soil_category,
                    "extracted": extracted,
                    "form": form,
                },
            )

    else:
        form = SoilDataForm()

    return render(request, "soilapp/index.html", {"form": form})




