from rest_framework import serializers

from .models import RiskyWord, RiskyWordSynonym


class RiskyWordSynonymSerializer(serializers.ModelSerializer):
    """Serializer for RiskyWordSynonym model."""
    class Meta:
        model = RiskyWordSynonym
        fields = ["id", "name", "is_active", "created", "updated"]
        read_only_fields = ["id", "created", "updated"]

    def validate_name(self, value):
        """Ensure name is not empty after stripping."""
        if not value or not value.strip():
            raise serializers.ValidationError("Name cannot be empty")
        return value.strip().lower()


class RiskyWordSerializer(serializers.ModelSerializer):
    """Serializer for RiskyWord model with nested synonyms."""
    synonyms = RiskyWordSynonymSerializer(many=True, required=False)

    class Meta:
        model = RiskyWord
        fields = [
            "id",
            "name",
            "is_active",
            "synonyms",
            "created",
            "updated",
        ]
        read_only_fields = ["id", "created", "updated"]

    def validate_name(self, value):
        """Ensure name is not empty after stripping."""
        if not value or not value.strip():
            raise serializers.ValidationError("Name cannot be empty")
        return value.strip().lower()

    def create(self, validated_data):
        """Create a new RiskyWord with related synonyms."""
        synonyms_data = validated_data.pop("synonyms", [])
        risky_word = RiskyWord.objects.create(**validated_data)

        for syn in synonyms_data:
            RiskyWordSynonym.objects.update_or_create(
                risky_word=risky_word,
                name=syn["name"].strip().lower(),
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
                RiskyWordSynonym.objects.update_or_create(
                    risky_word=instance,
                    name=syn["name"].strip().lower(),
                    defaults={"is_active": syn.get("is_active", True)},
                )

        return instance

