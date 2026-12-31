from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAdminUser, IsAuthenticated

from accounts.api_views import MobileSessionAuthentication

from .models import StubListing, TitikCOD, TransaksiCOD, Ulasan
from .serializers import TitikCODSerializer, TransaksiCODSerializer, UlasanSerializer

Status = TransaksiCOD.StatusTransaksi

# Perubahan status yang diizinkan
TRANSITIONS = {
    Status.DIAJUKAN: {Status.DISETUJUI, Status.DIBATALKAN},
    Status.DISETUJUI: {Status.SELESAI, Status.DIBATALKAN},
    Status.SELESAI: set(),
    Status.DIBATALKAN: set(),
}


class TitikCODViewSet(viewsets.ModelViewSet):
    """Semua orang boleh melihat titik COD; hanya admin yang boleh mengubahnya."""

    authentication_classes = [MobileSessionAuthentication]
    queryset = TitikCOD.objects.all()
    serializer_class = TitikCODSerializer

    def get_permissions(self):
        return [AllowAny() if self.request.method in SAFE_METHODS else IsAdminUser()]


class TransaksiCODViewSet(viewsets.ModelViewSet):
    """Transaksi hanya terlihat oleh buyer, seller, dan admin."""

    authentication_classes = [MobileSessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = TransaksiCOD.objects.select_related("listing", "listing__source")
    serializer_class = TransaksiCODSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_staff:
            return qs
        return qs.filter(Q(buyer=user) | Q(seller=user))

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        listing = serializer.validated_data["listing"]
        if listing.status != StubListing.ListingStatus.TERSEDIA:
            raise ValidationError("Maaf, item ini sudah tidak tersedia.")
        if TransaksiCOD.objects.filter(
            listing=listing, buyer=user, status__in=[Status.DIAJUKAN, Status.DISETUJUI]
        ).exists():
            raise ValidationError("Anda sudah memiliki pengajuan aktif untuk item ini.")
        serializer.save(
            buyer=user, seller=listing.seller, status=Status.DIAJUKAN, alasan_batal=""
        )

    @transaction.atomic
    def perform_update(self, serializer):
        transaksi = serializer.instance
        user = self.request.user
        old_status = transaksi.status
        new_status = serializer.validated_data.get("status", old_status)

        if {"titik_cod", "jadwal_temu", "catatan_buyer"} & serializer.validated_data.keys():
            if transaksi.buyer_id != user.id and not user.is_staff:
                raise PermissionDenied("Hanya pembeli yang dapat mengubah pengajuan.")
            if old_status != Status.DIAJUKAN:
                raise ValidationError("Pengajuan tidak dapat diubah karena sudah diproses.")

        if new_status == old_status:
            serializer.save()
            return

        if new_status not in TRANSITIONS[old_status]:
            raise ValidationError("Perubahan status tidak valid.")

        extra = {}
        stub = transaksi.listing
        if new_status == Status.DISETUJUI:
            if transaksi.seller_id != user.id and not user.is_staff:
                raise PermissionDenied("Hanya penjual yang dapat menyetujui pengajuan.")
            if stub.source_id:
                stub = StubListing.mirror_of(stub.source)
            if stub.status != StubListing.ListingStatus.TERSEDIA:
                raise ValidationError("Maaf, item ini sudah tidak tersedia.")
            stub_status = StubListing.ListingStatus.DIPESAN
        elif new_status == Status.SELESAI:
            extra["completed_at"] = timezone.now()
            stub_status = StubListing.ListingStatus.TERJUAL
        elif old_status == Status.DISETUJUI:
            stub_status = StubListing.ListingStatus.TERSEDIA
        else:
            # Membatalkan pengajuan yang belum disetujui tidak mengubah status listing:
            # item bisa saja sudah dipesan pembeli lain.
            stub_status = None

        serializer.save(**extra)
        if stub_status:
            stub.status = stub_status
            stub.save(update_fields=["status"])
            stub.sync_status_to_source()


class UlasanViewSet(viewsets.ModelViewSet):
    """Ulasan hanya terlihat oleh pihak dalam transaksi dan admin."""

    authentication_classes = [MobileSessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Ulasan.objects.all()
    serializer_class = UlasanSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user.is_staff:
            qs = qs.filter(Q(transaksi__buyer=user) | Q(transaksi__seller=user))
        transaksi_id = self.request.query_params.get("transaksi")
        if transaksi_id:
            qs = qs.filter(transaksi_id=transaksi_id)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        transaksi = serializer.validated_data["transaksi"]
        reviewee = transaksi.seller if user == transaksi.buyer else transaksi.buyer
        serializer.save(reviewer=user, reviewee=reviewee)
