import os
import uuid
from django.db import models
from django.contrib.auth.models import User  # Import Django's built-in User model

def user_document_path(instance, filename):
    return f'uploads/{instance.user_id}/{instance.id}/{filename}'


# TimeStamped Base Model for Auditable timestamps
class TimeStampedModel(models.Model):
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(default=uuid.uuid4, editable=False)
    # document = models.FileField(upload_to=os.getenv("DOCUMENT_UPLOAD_PATH", "upload_document/"))
    document = models.FileField(upload_to=user_document_path)
    title = models.CharField(max_length=100, null=True, blank=True)
    model_type = models.CharField(max_length=50, null=True, blank=True)
    status = models.CharField(max_length=15, default="Pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)


    def __str__(self):
        return f"Document {self.id} - {self.status}"
    class Meta:
        db_table = 'upload_documents'

class ChatData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(default=uuid.uuid4, editable=False)
    session_id = models.CharField(max_length=255, null=True, blank=True)
    chats = models.JSONField(default=list)
    timestamp = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)
    title = models.CharField(max_length=255, default="Untitled Chat")

    class Meta:
        db_table = 'chat_data'
       
        
class RiskSummary(models.Model):
    summary_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    declaration_id = models.UUIDField(unique=True, editable=False)
    declaration_summary = models.JSONField(default=list, blank=True)
    summary_rating = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'risk_summary'


# ========== Risky Word Management Models ==========
class RiskyWord(TimeStampedModel):
    """
    Parent model for risky words used by the Risk Engine.
    Stores the main risky word with activation status and audit trails.
    """
    name = models.CharField(max_length=255, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "risky_words"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["is_active"]),
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class RiskyWordSynonym(TimeStampedModel):
    """
    Child model for synonyms of risky words.
    Allows multiple related terms for a single risky word.
    """
    risky_word = models.ForeignKey(
        RiskyWord,
        related_name="synonyms",
        on_delete=models.CASCADE,
        db_index=True
    )
    name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "risky_word_synonyms"
        unique_together = ("risky_word", "name")
        ordering = ["name"]
        indexes = [
            models.Index(fields=["risky_word", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


