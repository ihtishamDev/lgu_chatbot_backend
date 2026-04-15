from django.db import models

# Create your models here.
class ProgramFee(models.Model):
    ProgramName = models.CharField(max_length=100)
    Fee = models.IntegerField()