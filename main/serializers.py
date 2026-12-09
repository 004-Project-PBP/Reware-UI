from django.utils.html import strip_tags
from rest_framework import serializers

from main.models import Brand, Category


class BrandSerializer(serializers.ModelSerializer):
    categories = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field="name",
    )
    is_followed = serializers.SerializerMethodField()
    follower_count = serializers.SerializerMethodField()
    submitted_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Brand
        fields = [
            "id",
            "name",
            "logo_url",
            "brand_type",
            "categories",
            "retail_price_min",
            "retail_price_max",
            "is_verified",
            "submitted_by",
            "is_followed",
            "follower_count",
        ]
        read_only_fields = ["id", "is_verified", "submitted_by"]

    def get_is_followed(self, obj):
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return False
        return obj.followers.filter(pk=request.user.pk).exists()

    def get_follower_count(self, obj):
        return obj.followers.count()


class BrandSuggestionSerializer(serializers.ModelSerializer):
    # Accepts a list of Category IDs (optional)
    categories = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.all(),
        required=False,
    )

    class Meta:
        model = Brand
        fields = [
            "id",
            "name",
            "logo_url",
            "brand_type",
            "categories",
            "retail_price_min",
            "retail_price_max",
            "is_verified",
        ]
        read_only_fields = ["id", "is_verified"]

    def validate_name(self, value):
        value = strip_tags(value).strip()
        if not value:
            raise serializers.ValidationError("Brand name cannot be empty.")
        return value

    def validate(self, attrs):
        min_price = attrs.get("retail_price_min", 0)
        max_price = attrs.get("retail_price_max", 0)
        if max_price and min_price > max_price:
            raise serializers.ValidationError(
                {"retail_price_max": "Max retail price must be >= min retail price."}
            )
        return attrs