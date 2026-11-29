from django.contrib import admin
from .models import Report, StatusHistory


class StatusHistoryInline(admin.TabularInline):
    model = StatusHistory
    extra = 0
    readonly_fields = ["author", "created_at"]


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["ticket_number", "name", "category", "location", "status", "urgency", "reporter", "created_at"]
    list_filter = ["status", "urgency", "category"]
    search_fields = ["ticket_number", "name", "location", "reporter__username"]
    inlines = [StatusHistoryInline]
