from rest_framework import serializers
from .models import RiskyWord


class RiskyWordSerializer(serializers.ModelSerializer):
    """Serializer for RiskyWord model with validation."""
    
    class Meta:
        model = RiskyWord
        fields = [
            "id",
            "name",
            "is_active",
            "created",
            "updated",
        ]
        read_only_fields = ["id", "created", "updated"]

    def validate_name(self, value):
        """Validate word name: length and format."""
        if not value or not value.strip():
            raise serializers.ValidationError("Word name cannot be empty")
        
        if len(value) > 255:
            raise serializers.ValidationError("Word name exceeds maximum length of 255 characters")
        
        normalized = value.strip().lower()
        
        # Check for duplicate active word names (excluding current instance in update)
        instance = self.instance
        existing = RiskyWord.objects.filter(
            name=normalized,
            is_active=True
        )
        
        if instance:
            existing = existing.exclude(id=instance.id)
        
        if existing.exists():
            raise serializers.ValidationError("An active word with this name already exists")
        
        return normalized

