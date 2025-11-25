from django.db import models

class SoilData(models.Model):
    name = models.CharField(max_length=100, default="soil")
    pH = models.FloatField()
    nitrogen = models.FloatField()
    phosphorus = models.FloatField()
    potassium = models.FloatField()

    def __str__(self):
        return self.name
