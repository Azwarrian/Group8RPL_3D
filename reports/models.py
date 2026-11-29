from django.conf import settings
from django.db import models
from django.db.models import Max


class Report(models.Model):
    STATUS_CHOICES = [
        ("Menunggu", "Menunggu"),
        ("Diproses", "Diproses"),
        ("Selesai", "Selesai"),
    ]
    URGENCY_CHOICES = [
        ("Rendah", "Rendah"),
        ("Sedang", "Sedang"),
        ("Tinggi", "Tinggi"),
    ]

    ticket_number = models.CharField(max_length=20, unique=True, blank=True)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports")
    name = models.CharField(max_length=80)
    category = models.CharField(max_length=40)
    location = models.CharField(max_length=80)
    damage_date = models.DateField()
    urgency = models.CharField(max_length=10, choices=URGENCY_CHOICES, default="Sedang")
    description = models.TextField(max_length=300, blank=True)
    photo = models.ImageField(upload_to="reports/", blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Menunggu")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            max_number = Report.objects.aggregate(value=Max("id"))["value"] or 0
            self.ticket_number = f"FR-{max_number + 1:04d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.ticket_number} - {self.name}"


class StatusHistory(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=10, choices=Report.STATUS_CHOICES)
    note = models.TextField(max_length=200, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
