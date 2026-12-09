from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.models import FavoriteBrand
from accounts.serializers import FavoriteBrandSerializer, ProfileSerializer, RegisterSerializer


class MobileSessionAuthentication(SessionAuthentication):
    """Session login for the Flutter app, which sends the session cookie but no CSRF token."""

    def enforce_csrf(self, request):
        return


# Register, login, logout

@api_view(["POST"])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(ProfileSerializer(user.profile).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([AllowAny])
def login_view(request):
    email = request.data.get("email", "").strip().lower()
    password = request.data.get("password", "")
    user = authenticate(request, username=email, password=password)

    if user is None:
        # authenticate() also returns None for blocked accounts, so tell them apart
        blocked = User.objects.filter(username=email, is_active=False).first()
        if blocked is not None and blocked.check_password(password):
            message = "Akun ini sedang dinonaktifkan. Hubungi admin."
        else:
            message = "Email atau password salah."
        return Response({"detail": message}, status=status.HTTP_401_UNAUTHORIZED)

    login(request, user)
    return Response(ProfileSerializer(user.profile).data)


@api_view(["POST"])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request)
    return Response({"detail": "Berhasil logout."})


# Profile

@api_view(["GET", "PATCH"])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([IsAuthenticated])
def profile(request):
    if request.method == "GET":
        return Response(ProfileSerializer(request.user.profile).data)

    serializer = ProfileSerializer(request.user.profile, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["GET", "POST"])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([IsAuthenticated])
def favorite_brands(request):
    if request.method == "GET":
        return Response(FavoriteBrandSerializer(request.user.favorite_brands.all(), many=True).data)

    serializer = FavoriteBrandSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    serializer.save(user=request.user)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([IsAuthenticated])
def favorite_brand_delete(request, pk):
    get_object_or_404(FavoriteBrand, pk=pk, user=request.user).delete()
    return Response(status=status.HTTP_204_NO_CONTENT)
