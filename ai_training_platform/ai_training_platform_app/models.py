import uuid
from django.db import models

class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)  
    document = models.FileField(upload_to='upload_documents/')
    
    STATUS_CHOICES = [
        (-1, 'Pending'),
        (0, 'Rejected'),
        (1, 'Approved'),
    ]
    status = models.IntegerField(choices=STATUS_CHOICES, default=-1)

    def __str__(self):
        return f"Document {self.user_id}"

    class Meta:
        db_table = 'upload_documents'
