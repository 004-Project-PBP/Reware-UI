from rest_framework import serializers

from accounts.forms import AccountCreateForm
from accounts.models import FavoriteBrand, Profile


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=Profile.ROLE_CHOICES)
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        # Same rules as the web register form (@ui.ac.id email, unique, password strength)
        self.form = AccountCreateForm(data)
        if not self.form.is_valid():
            raise serializers.ValidationError(self.form.errors)
        return data

    def create(self, validated_data):
        return self.form.save()


class ProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    name = serializers.CharField(read_only=True)
    is_complete = serializers.BooleanField(read_only=True)
    id_user = serializers.IntegerField(source="user.id", read_only=True)
    is_admin = serializers.BooleanField(source="user.is_staff", read_only=True)

    class Meta:
        model = Profile
        fields = [
            "id_user", "is_admin", "email", "name", "role", "display_name", "faculty", "batch",
            "phone", "photo_url", "cod_point", "is_verified", "is_complete",
        ]
        read_only_fields = ["role", "is_verified"]


class FavoriteBrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = FavoriteBrand
        fields = ["id", "brand"]

    def validate_brand(self, brand):
        if self.context["request"].user.favorite_brands.filter(brand=brand).exists():
            raise serializers.ValidationError("Brand ini sudah ada di daftar favoritmu.")
        return brand
