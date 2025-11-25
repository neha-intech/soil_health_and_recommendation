from django import forms

class SoilDataForm(forms.Form):
    pH = forms.FloatField(label="pH", required=False)
    nitrogen = forms.FloatField(label="Nitrogen (N)", required=False)
    phosphorus = forms.FloatField(label="Phosphorus (P)", required=False)
    potassium = forms.FloatField(label="Potassium (K)", required=False)
    report_file = forms.FileField(label="Upload Soil Report", required=False)


