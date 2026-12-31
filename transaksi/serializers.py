from rest_framework import serializers
from listings.models import Listing
from .models import StubListing, TitikCOD, TransaksiCOD, Ulasan


class ListingOrStubField(serializers.Field):
    """Accepts a Modul 3 Listing ID (auto-mirrored to StubListing) or an existing StubListing ID."""

    def to_representation(self, value):
        return value.source_id if value.source_id else value.id

    def to_internal_value(self, data):
        try:
            pk = int(data)
        except (TypeError, ValueError):
            raise serializers.ValidationError("ID listing tidak valid.")

        real_listing = Listing.objects.filter(pk=pk).first()
        if real_listing:
            return StubListing.mirror_of(real_listing)

        stub = StubListing.objects.filter(pk=pk).first()
        if stub:
            return stub

        raise serializers.ValidationError(f"Listing dengan ID {pk} tidak ditemukan.")


class TitikCODSerializer(serializers.ModelSerializer):
    class Meta:
        model = TitikCOD
        fields = '__all__'


class TransaksiCODSerializer(serializers.ModelSerializer):
    listing = ListingOrStubField()

    class Meta:
        model = TransaksiCOD
        fields = '__all__'
        # Buyer dan seller ditentukan server dari sesi login dan listing.
        read_only_fields = ['buyer', 'seller', 'completed_at']

    def validate(self, attrs):
        if self.instance:
            # Listing tidak bisa diganti setelah pengajuan dibuat
            attrs.pop('listing', None)
        elif attrs['listing'].seller == self.context['request'].user:
            raise serializers.ValidationError(
                "Buyer tidak dapat mengajukan pembelian pada barang miliknya sendiri."
            )
        return attrs


class UlasanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ulasan
        fields = '__all__'
        # Reviewer dan reviewee ditentukan server dari sesi login dan transaksi.
        read_only_fields = ['reviewer', 'reviewee']

    def validate(self, attrs):
        transaksi = attrs['transaksi']
        user = self.context['request'].user
        if user not in (transaksi.buyer, transaksi.seller):
            raise serializers.ValidationError(
                "Hanya pihak yang terlibat dalam transaksi yang dapat memberi ulasan."
            )
        if transaksi.status != TransaksiCOD.StatusTransaksi.SELESAI:
            raise serializers.ValidationError(
                "Ulasan hanya dapat ditulis setelah transaksi berstatus Selesai."
            )
        if Ulasan.objects.filter(transaksi=transaksi, reviewer=user).exists():
            raise serializers.ValidationError("Anda sudah memberi ulasan untuk transaksi ini.")
        return attrs
