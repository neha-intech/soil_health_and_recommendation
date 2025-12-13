from django.db import models

class SoilData(models.Model):
    name = models.CharField(max_length=100, default="soil")
    pH = models.FloatField()
    nitrogen = models.FloatField()
    phosphorus = models.FloatField()
    potassium = models.FloatField()

    def __str__(self):
        return self.name


# 🔥 NEW MODEL – stores history of uploaded reports
class SoilReportHistory(models.Model):
    uploaded_at = models.DateTimeField(auto_now_add=True)

    # original values (after merge form + OCR)
    pH = models.FloatField(null=True, blank=True)
    nitrogen = models.FloatField(null=True, blank=True)
    phosphorus = models.FloatField(null=True, blank=True)
    potassium = models.FloatField(null=True, blank=True)

    # OCR raw text
    raw_text = models.TextField(null=True, blank=True)

    # results
    soil_score = models.IntegerField(null=True, blank=True)
    soil_category = models.CharField(max_length=50, null=True, blank=True)

    def __str__(self):
        return f"Report {self.id} - {self.uploaded_at.strftime('%Y-%m-%d %H:%M')}"
