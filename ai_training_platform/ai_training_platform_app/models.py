import os
import uuid
from django.db import models
from django.contrib.auth.models import User  # Import Django's built-in User model

def user_document_path(instance, filename):
    return f'uploads/{instance.user_id}/{instance.id}/{filename}'


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(default=uuid.uuid4, editable=False)
    # document = models.FileField(upload_to=os.getenv("DOCUMENT_UPLOAD_PATH", "upload_document/"))
    document = models.FileField(upload_to=user_document_path)
    title = models.CharField(max_length=100, null=True, blank=True)
    model_type = models.CharField(max_length=50, null=True, blank=True)
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("rejected", "Rejected"),
        ("approved", "Approved"),
    ]
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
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

    class Meta:
        db_table = 'chat_data'