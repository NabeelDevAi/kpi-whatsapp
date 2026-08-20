from django.contrib import admin

from .models import AgentTurnLog, ConversationState, HttpLog, KPISubmission


@admin.register(KPISubmission)
class KPISubmissionAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "kpi_list_id", "status", "updated_at",
                    "completed_at")
    list_filter = ("status", "kpi_list_id")


@admin.register(ConversationState)
class ConversationStateAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "last_asked_kpi", "turn_count",
                    "pass_number", "updated_at")


@admin.register(AgentTurnLog)
class AgentTurnLogAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "turn_number", "case_detected",
                    "duration_ms", "created_at")
    list_filter = ("case_detected", "phone_number")


@admin.register(HttpLog)
class HttpLogAdmin(admin.ModelAdmin):
    list_display = ("direction", "phone_number", "url", "status_code",
                    "created_at")
    list_filter = ("direction",)
