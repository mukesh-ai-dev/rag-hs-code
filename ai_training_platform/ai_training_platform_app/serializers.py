from rest_framework import serializers
from django.db.models import Q

from .models import RiskyWord, RiskyWordSynonym

# Constants
MAX_NAME_LENGTH = 255
MAX_SYNONYMS_PER_WORD = 200
ERR_004_CODE = "Err004"  # Duplicate word error
ERR_005_CODE = "Err005"  # Confirm delete stem word
ERR_006_CODE = "Err006"  # Confirm delete synonym


class RiskyWordSynonymSerializer(serializers.ModelSerializer):
    """Serializer for RiskyWordSynonym model with validations."""
    
    class Meta:
        model = RiskyWordSynonym
        fields = ["id", "name", "is_active", "created", "updated"]
        read_only_fields = ["id", "created", "updated"]

    def validate_name(self, value):
        """Validate synonym name: length and format."""
        if not value or not value.strip():
            raise serializers.ValidationError("Synonym name cannot be empty")
        
        if len(value) > MAX_NAME_LENGTH:
            raise serializers.ValidationError(
                f"Synonym name exceeds max length of {MAX_NAME_LENGTH} characters"
            )
        
        normalized = value.strip().lower()
        return normalized


class RiskyWordSerializer(serializers.ModelSerializer):
    """Serializer for RiskyWord model with nested synonyms and validations."""
    
    synonyms = RiskyWordSynonymSerializer(many=True, required=False)
    synonym_count = serializers.SerializerMethodField()

    class Meta:
        model = RiskyWord
        fields = [
            "id",
            "name",
            "is_active",
            "synonyms",
            "synonym_count",
            "created",
            "updated",
        ]
        read_only_fields = ["id", "created", "updated", "synonym_count"]

    def validate_name(self, value):
        """Validate word name: length, format, and uniqueness for active words."""
        if not value or not value.strip():
            raise serializers.ValidationError("Word name cannot be empty")
        
        if len(value) > MAX_NAME_LENGTH:
            raise serializers.ValidationError(
                f"Word name exceeds max length of {MAX_NAME_LENGTH} characters"
            )
        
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
            raise serializers.ValidationError(
                f"An active word with this name already exists ({ERR_004_CODE})"
            )
        
        return normalized

    def validate(self, data):
        """Validate synonyms count."""
        synonyms_data = data.get("synonyms", [])
        
        if len(synonyms_data) > MAX_SYNONYMS_PER_WORD:
            raise serializers.ValidationError(
                f"Maximum {MAX_SYNONYMS_PER_WORD} synonyms allowed per word"
            )
        
        # Check for duplicate synonyms
        synonym_names = [syn.get("name", "").strip().lower() for syn in synonyms_data]
        if len(synonym_names) != len(set(synonym_names)):
            raise serializers.ValidationError("Duplicate synonym names provided")
        
        return data

    def get_synonym_count(self, obj):
        """Return count of active synonyms."""
        return obj.synonyms.filter(is_active=True).count()

    def create(self, validated_data):
        """Create a new RiskyWord with related synonyms."""
        synonyms_data = validated_data.pop("synonyms", [])
        risky_word = RiskyWord.objects.create(**validated_data)

        for syn in synonyms_data:
            syn_name = syn["name"].strip().lower()
            RiskyWordSynonym.objects.update_or_create(
                risky_word=risky_word,
                name=syn_name,
                defaults={"is_active": syn.get("is_active", True)},
            )

        return risky_word

    def update(self, instance, validated_data):
        """Update an existing RiskyWord with related synonyms."""
        synonyms_data = validated_data.pop("synonyms", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if synonyms_data is not None:
            for syn in synonyms_data:
                syn_name = syn["name"].strip().lower()
                RiskyWordSynonym.objects.update_or_create(
                    risky_word=instance,
                    name=syn_name,
                    defaults={"is_active": syn.get("is_active", True)},
                )

        return instance

