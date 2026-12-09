from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from main.models import Brand
from main.serializers import BrandSerializer, BrandSuggestionSerializer

from rest_framework.authentication import SessionAuthentication


class CsrfExemptSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        return  # Skip CSRF check for mobile session cookie requests

class BrandViewSet(viewsets.ReadOnlyModelViewSet):
    """
    - GET  /api/brands/             -> Verified brand catalog (supports ?q= and ?brand_type=)
    - GET  /api/brands/<id>/        -> Brand detail with retail reference prices
    - POST /api/brands/<id>/follow/ -> Toggle follow/unfollow (auth required)
    """
    authentication_classes = [CsrfExemptSessionAuthentication]
    serializer_class = BrandSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = (
            Brand.objects.filter(is_verified=True)
            .prefetch_related("categories", "followers")
            .order_by("name")
        )
        query = self.request.query_params.get("q", "").strip()
        if query:
            qs = qs.filter(name__icontains=query)

        brand_type = self.request.query_params.get("brand_type", "").strip()
        if brand_type:
            qs = qs.filter(brand_type=brand_type)

        return qs

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def follow(self, request, pk=None):
        brand = self.get_object()
        if brand.followers.filter(pk=request.user.pk).exists():
            brand.followers.remove(request.user)
        else:
            brand.followers.add(request.user)

        serializer = self.get_serializer(brand)
        return Response(serializer.data, status=status.HTTP_200_OK)


class BrandSuggestionViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    """
    - POST /api/brand-suggestions/ -> Submit a new unverified brand suggestion (auth required)
    """
    authentication_classes = [CsrfExemptSessionAuthentication]
    queryset = Brand.objects.all()
    serializer_class = BrandSuggestionSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(submitted_by=self.request.user, is_verified=False)