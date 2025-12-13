from django.shortcuts import render
from .forms import SoilDataForm
from PIL import Image
import pytesseract
import io
from pdf2image import convert_from_bytes
import re
from django.contrib.auth.decorators import login_required
from PyPDF2 import PdfReader
from .models import SoilData
from django.contrib.staticfiles import finders
from reportlab.lib.utils import ImageReader
import os
from django.conf import settings
BASE_DIR = settings.BASE_DIR
from reportlab.lib.pagesizes import A4



# PDF
from django.http import HttpResponse
from reportlab.pdfgen import canvas


# Correct Tesseract Path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# ---------- DIRECT TEXT PDF EXTRACTOR ----------
def extract_text_direct_from_pdf(file_bytes):
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text.strip()
    except:
        return ""


# ---------- OCR IMAGE EXTRACTOR ----------
def extract_text_from_image_file(file_bytes):
    image = Image.open(io.BytesIO(file_bytes))
    if image.mode != "RGB":
        image = image.convert("RGB")

    return pytesseract.image_to_string(
        image,
        config="--psm 6 -c tessedit_char_blacklist=/\\"
    )


# ---------- OCR PDF EXTRACTOR (fallback) ----------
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


# ---------- VALUE PARSER ----------
def parse_values_from_text(text):
    if not text:
        return {}

    text = text.lower()
    clean = re.sub(r"\s+", " ", text)

    def extract(pattern):
        match = re.search(pattern, clean)
        if not match:
            return None
        val = match.group(1)
        try:
            return float(val)
        except:
            return None

    return {
        "pH": extract(r"ph[^0-9]*([0-9]+(?:\.[0-9]+)?)"),
        "nitrogen": extract(r"(?:nitrogen|n)[^0-9]*([0-9]+(?:\.[0-9]+)?)"),
        "phosphorus": extract(r"(?:phosphorus|p)[^0-9]*([0-9]+(?:\.[0-9]+)?)"),
        "potassium": extract(r"(?:potassium|k)[^0-9]*([0-9]+(?:\.[0-9]+)?)"),
    }


# ---------- MAIN VIEW ----------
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

                if filename.endswith(".pdf"):
                    text = extract_text_direct_from_pdf(file_bytes)
                    if not text.strip():
                        text = extract_text_from_pdf_file(file_bytes)
                else:
                    text = extract_text_from_image_file(file_bytes)

                parsed = parse_values_from_text(text)

                for key, val in parsed.items():
                    if val is not None and (data.get(key) in [None, ""]):
                        data[key] = val

                extracted = {"raw_text": text, "parsed": parsed}

            # ---------------- ANALYSIS LOGIC ----------------

            recommendations = []
            crop_suggestions = []

            def safe(v):
                try:
                    return float(v)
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
                        "Wheat", "Rice", "Maize", "Sugarcane", "Cotton", "Mustard", "Onion"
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

            # ---------- FERTILIZER INFO ----------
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

            soil_category = (
                "Good" if soil_score >= 7 else
                "Moderate" if soil_score >= 4 else
                "Poor"
            )

            # Save Data
            if ph is not None and n is not None and p is not None and k is not None:
                # SoilData.objects.create(
                #     name=request.user.username,
                #     pH=ph,
                #     nitrogen=n,
                #     phosphorus=p,
                #     potassium=k,
                # )
                new_report = SoilData.objects.create(
                 name=request.user.username,
                 pH=ph,
                 nitrogen=n,
                 phosphorus=p,
                potassium=k,
           )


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
                    "report_id": new_report.id,

                },
            )

    else:
        form = SoilDataForm()

    return render(request, "soilapp/index.html", {"form": form})


@login_required(login_url="/accounts/login/")
def my_reports(request):
    reports = SoilData.objects.filter(name=request.user.username).order_by("-id")
    return render(request, "soilapp/my_reports.html", {"reports": reports})


# ---------- ADD: DOWNLOAD PDF FUNCTION ----------
# ---------- ADD: DOWNLOAD PDF FUNCTION ----------

from reportlab.lib.utils import ImageReader
from reportlab.lib.pagesizes import A4

# Logo Path
logo_path = os.path.join(BASE_DIR, "soilapp", "static", "soilapp", "logo.png")


@login_required(login_url="/accounts/login/")
def download_pdf(request, report_id):
    from datetime import datetime

    report = SoilData.objects.filter(id=report_id, name=request.user.username).first()
    if not report:
        return HttpResponse("Invalid Report ID")

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="soil_report_{report_id}.pdf"'

    p = canvas.Canvas(response)

    # ----- ADD LOGO (TOP-RIGHT) -----
    try:
        logo = ImageReader(logo_path)

        # Page width and height
        width, height = A4

        # Logo size
        logo_width = 70
        logo_height = 70

        # Top-right position
        x = width - logo_width - 40   # Right margin
        y = height - logo_height - 40 # Top margin

        p.drawImage(
            logo,
            x, y,
            width=logo_width,
            height=logo_height,
            preserveAspectRatio=True,
            mask='auto'
        )

    except Exception as e:
        print("Logo error:", e)

    # Title
    p.setFont("Helvetica-Bold", 20)
    p.drawString(130, 800, "Soil Analysis Report")

    # Date & Time
    now = datetime.now().strftime("%d-%m-%Y  |  %I:%M %p")
    p.setFont("Helvetica", 12)
    p.drawString(50, 750, f"Date: {now}")

    # Basic Details
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, 720, "Soil Test Values:")

    p.setFont("Helvetica", 12)
    p.drawString(70, 700, f"pH Level: {report.pH}")
    p.drawString(70, 680, f"Nitrogen (N): {report.nitrogen}")
    p.drawString(70, 660, f"Phosphorus (P): {report.phosphorus}")
    p.drawString(70, 640, f"Potassium (K): {report.potassium}")

    # Score Calculation
    score = 0
    ph = report.pH

    if 6.0 <= ph <= 7.0: score += 3
    elif 5.5 <= ph <= 7.5: score += 2
    else: score += 1

    if report.nitrogen >= 10: score += 3
    elif report.nitrogen >= 5: score += 2
    else: score += 1

    if report.phosphorus >= 10: score += 2
    else: score += 1

    if report.potassium >= 10: score += 2
    else: score += 1

    category = "Good" if score >= 7 else "Moderate" if score >= 4 else "Poor"

    # Soil Summary
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, 610, "Soil Health Summary:")

    p.setFont("Helvetica", 12)
    p.drawString(70, 590, f"Soil Score: {score}/10")
    p.drawString(70, 570, f"Category: {category}")

    # Crop Recommendations
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, 540, "Recommended Crops:")
    p.setFont("Helvetica", 12)

    if ph < 5.5:
        crops = ["Potato", "Sweet Potato", "Groundnut", "Tomato"]
    elif ph > 7.5:
        crops = ["Barley", "Beetroot", "Millet", "Pulses"]
    else:
        crops = ["Wheat", "Rice", "Maize", "Sugarcane", "Cotton", "Mustard", "Onion"]

    p.drawString(70, 520, ", ".join(crops))

    # Fertilizer Recommendations
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, 490, "Fertilizer Recommendations:")
    p.setFont("Helvetica", 12)

    y = 470

    if report.nitrogen < 10:
        p.drawString(70, y, "Nitrogen (N): Low | Urea | 30–40 kg/acre")
    else:
        p.drawString(70, y, "Nitrogen (N): Good")
    y -= 20

    if report.phosphorus < 10:
        p.drawString(70, y, "Phosphorus (P): Low | DAP | 20–25 kg/acre")
    else:
        p.drawString(70, y, "Phosphorus (P): Good")
    y -= 20

    if report.potassium < 10:
        p.drawString(70, y, "Potassium (K): Low | MOP | 20–25 kg/acre")
    else:
        p.drawString(70, y, "Potassium (K): Good")
    y -= 20

    if ph < 5.5:
        p.drawString(70, y, "pH: Low | Add Lime")
    elif ph > 7.5:
        p.drawString(70, y, "pH: High | Add Organic Compost")
    else:
        p.drawString(70, y, "pH: Good")

    p.showPage()
    p.save()

    return response
