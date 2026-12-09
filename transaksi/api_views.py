from django.utils import timezone
from rest_framework import viewsets
from .models import StubListing, TitikCOD, TransaksiCOD, Ulasan
from .serializers import TitikCODSerializer, TransaksiCODSerializer, UlasanSerializer


class TitikCODViewSet(viewsets.ModelViewSet):
    queryset = TitikCOD.objects.all()
    serializer_class = TitikCODSerializer


class TransaksiCODViewSet(viewsets.ModelViewSet):
    queryset = TransaksiCOD.objects.all()
    serializer_class = TransaksiCODSerializer

    def perform_update(self, serializer):
        transaksi = serializer.save()
        stub = transaksi.listing
        if transaksi.status == TransaksiCOD.StatusTransaksi.DISETUJUI:
            stub.status = StubListing.ListingStatus.DIPESAN
            stub.save(update_fields=['status'])
            stub.sync_status_to_source()
        elif transaksi.status == TransaksiCOD.StatusTransaksi.SELESAI:
            if not transaksi.completed_at:
                transaksi.completed_at = timezone.now()
                transaksi.save(update_fields=['completed_at'])
            stub.status = StubListing.ListingStatus.TERJUAL
            stub.save(update_fields=['status'])
            stub.sync_status_to_source()
        elif transaksi.status == TransaksiCOD.StatusTransaksi.DIBATALKAN:
            stub.status = StubListing.ListingStatus.TERSEDIA
            stub.save(update_fields=['status'])
            stub.sync_status_to_source()


class UlasanViewSet(viewsets.ModelViewSet):
    queryset = Ulasan.objects.all()
    serializer_class = UlasanSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        transaksi_id = self.request.query_params.get('transaksi')
        if transaksi_id:
            qs = qs.filter(transaksi_id=transaksi_id)
        return qs