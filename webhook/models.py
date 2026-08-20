from django.db import models


class Status(models.TextChoices):
    ACTIVE = "ACTIVE"
    COMPLETE = "COMPLETE"
    ABANDONED = "ABANDONED"


class KPISubmission(models.Model):
    """Collected KPI values for a phone number (SRS §5.1)."""

    phone_number = models.CharField(max_length=20, unique=True)
    kpi_list_id = models.CharField(max_length=50)
    values = models.JSONField(default=dict)  # {kpi_id: value}
    status = models.CharField(max_length=20, choices=Status.choices,
                              default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.phone_number} [{self.kpi_list_id}] {self.status}"


class ConversationState(models.Model):
    """Live conversation state per phone number (SRS §5.2 + FR-010 skip logic)."""

    phone_number = models.CharField(max_length=20, unique=True)
    pending_kpis = models.JSONField(default=list)  # ordered kpi ids not yet collected
    last_asked_kpi = models.CharField(max_length=100, null=True, blank=True)
    turn_count = models.IntegerField(default=0)
    # Skip / circle-back support (user-approved FR-010 resolution):
    reask_count = models.IntegerField(default=0)   # re-asks of last_asked_kpi
    skipped_kpis = models.JSONField(default=list)  # dodged twice, deferred
    pass_number = models.IntegerField(default=1)   # 1 = first pass, 2 = circle-back
    last_language = models.CharField(max_length=10, default="ur")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.phone_number} pending={len(self.pending_kpis)}"


class AgentTurnLog(models.Model):
    """Full trace of one agent turn for the dashboard (SRS §5.3)."""

    phone_number = models.CharField(max_length=20)
    turn_number = models.IntegerField()
    incoming_message = models.TextField()
    case_detected = models.CharField(max_length=10)  # CASE_1..CASE_4 / ERROR
    extracted_kpis = models.JSONField(default=dict)
    llm_prompt = models.TextField(blank=True)    # extraction call prompt
    llm_response = models.TextField(blank=True)  # extraction call raw response
    llm_calls = models.JSONField(default=list)   # [{purpose, prompt, response, tokens, duration_ms}]
    llm_tokens_used = models.IntegerField(null=True, blank=True)
    nodes_executed = models.JSONField(default=list)  # ordered node ids
    node_traces = models.JSONField(default=list)     # [{node, duration_ms, state_delta}]
    reply_sent = models.TextField(blank=True)
    duration_ms = models.IntegerField(null=True, blank=True)
    error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.phone_number} turn {self.turn_number} {self.case_detected}"


class HttpLog(models.Model):
    """Raw inbound/outbound HTTP exchanges (FR-014)."""

    class Direction(models.TextChoices):
        IN = "IN"
        OUT = "OUT"

    direction = models.CharField(max_length=3, choices=Direction.choices)
    phone_number = models.CharField(max_length=20, blank=True)
    url = models.CharField(max_length=500)
    payload = models.JSONField(default=dict)
    status_code = models.IntegerField(null=True, blank=True)
    error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.direction} {self.phone_number} {self.status_code}"
