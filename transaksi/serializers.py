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
    seller = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = TransaksiCOD
        fields = '__all__'

    def validate(self, attrs):
        listing = attrs.get('listing') or getattr(self.instance, 'listing', None)
        buyer = attrs.get('buyer') or getattr(self.instance, 'buyer', None)
        if listing and buyer and buyer == listing.seller:
            raise serializers.ValidationError(
                "Buyer tidak dapat mengajukan pembelian pada barang miliknya sendiri."
            )
        return attrs


class UlasanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ulasan
        fields = '__all__'

    def validate(self, attrs):
        transaksi = attrs.get('transaksi')
        reviewer = attrs.get('reviewer')
        reviewee = attrs.get('reviewee')
        if transaksi and transaksi.status != TransaksiCOD.StatusTransaksi.SELESAI:
            raise serializers.ValidationError(
                "Ulasan hanya dapat ditulis setelah transaksi berstatus Selesai."
            )
        if reviewer and reviewee and reviewer == reviewee:
            raise serializers.ValidationError("Tidak dapat memberi ulasan kepada diri sendiri.")
        return attrs