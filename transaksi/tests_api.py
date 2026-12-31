from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from listings.models import Listing

from .models import StubListing, TitikCOD, TransaksiCOD, Ulasan

User = get_user_model()
API = "/transaksi/api/"


class TransaksiApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller, cls.buyer, cls.rival, cls.outsider = (
            User.objects.create_user(n) for n in ("seller", "buyer", "rival", "outsider")
        )
        cls.admin = User.objects.create_user("admin", is_staff=True)
        cls.listing = Listing.objects.create(
            seller=cls.seller, title="Jaket", price=90000, cod_point="Stasiun UI"
        )
        cls.titik = TitikCOD.objects.create(nama_lokasi="Stasiun UI", latitude=-6.36, longitude=106.83)

    def send(self, user, method, path, data=None):
        self.client.logout()
        if user:
            self.client.force_login(user)
        return getattr(self.client, method)(API + path, data, content_type="application/json")

    def trx(self, buyer=None, status="DIAJUKAN"):
        return TransaksiCOD.objects.create(
            listing=StubListing.mirror_of(self.listing), buyer=buyer or self.buyer,
            seller=self.seller, titik_cod=self.titik, status=status,
            jadwal_temu=timezone.now() + timedelta(days=1),
        )

    def payload(self, **extra):
        return {
            "listing": self.listing.id, "titik_cod": str(self.titik.id),
            "jadwal_temu": (timezone.now() + timedelta(days=1)).isoformat(), **extra,
        }

    def set_status(self, user, trx, status):
        return self.send(user, "patch", f"transaksi/{trx.id}/", {"status": status}).status_code

    def listing_status(self):
        self.listing.refresh_from_db()
        return self.listing.status

    def test_anonymous_is_rejected(self):
        t = self.trx()
        for method, path, data in [
            ("get", "transaksi/", None), ("get", f"transaksi/{t.id}/", None),
            ("post", "transaksi/", self.payload()),
            ("patch", f"transaksi/{t.id}/", {"status": "DIBATALKAN"}),
            ("get", "ulasan/", None), ("post", "titik-cod/", {}),
        ]:
            self.assertEqual(self.send(None, method, path, data).status_code, 403, (method, path))
        self.assertEqual(self.send(None, "get", "titik-cod/").status_code, 200)

    def test_only_participants_and_admin_see_transaction(self):
        t = self.trx()
        for user, count in [(self.buyer, 1), (self.seller, 1), (self.admin, 1), (self.outsider, 0)]:
            self.assertEqual(len(self.send(user, "get", "transaksi/").json()), count)
        self.assertEqual(self.set_status(self.outsider, t, "DIBATALKAN"), 404)

    def test_nobody_can_delete_transaction(self):
        t = self.trx()
        self.assertEqual(self.send(self.buyer, "delete", f"transaksi/{t.id}/").status_code, 405)

    def test_create_ignores_spoofed_buyer_and_status(self):
        r = self.send(self.buyer, "post", "transaksi/",
                      self.payload(buyer=self.outsider.id, seller=self.outsider.id, status="SELESAI"))
        self.assertEqual(r.status_code, 201, r.content)
        t = TransaksiCOD.objects.get()
        self.assertEqual((t.buyer, t.seller, t.status), (self.buyer, self.seller, "DIAJUKAN"))

    def test_create_rejects_own_duplicate_and_unavailable_listing(self):
        self.assertEqual(self.send(self.seller, "post", "transaksi/", self.payload()).status_code, 400)
        self.trx()
        self.assertEqual(self.send(self.buyer, "post", "transaksi/", self.payload()).status_code, 400)
        Listing.objects.filter(pk=self.listing.pk).update(status="sold")
        self.assertEqual(self.send(self.rival, "post", "transaksi/", self.payload()).status_code, 400)

    def test_approve_and_complete(self):
        t = self.trx()
        self.assertEqual(self.set_status(self.buyer, t, "DISETUJUI"), 403)
        self.assertEqual(self.set_status(self.buyer, t, "SELESAI"), 400)
        self.assertEqual(self.set_status(self.seller, t, "DISETUJUI"), 200)
        self.assertEqual(self.listing_status(), "booked")
        self.assertEqual(self.set_status(self.buyer, t, "SELESAI"), 200)
        self.assertEqual(self.listing_status(), "sold")
        self.assertEqual(self.set_status(self.seller, t, "DIBATALKAN"), 400)
        t.refresh_from_db()
        self.assertIsNotNone(t.completed_at)

    def test_rival_cannot_free_or_double_book_a_booked_listing(self):
        t, other = self.trx(), self.trx(buyer=self.rival)
        self.set_status(self.seller, t, "DISETUJUI")
        self.assertEqual(self.set_status(self.seller, other, "DISETUJUI"), 400)
        self.assertEqual(self.set_status(self.rival, other, "DIBATALKAN"), 200)
        self.assertEqual(self.listing_status(), "booked")
        self.assertEqual(self.set_status(self.buyer, t, "DIBATALKAN"), 200)
        self.assertEqual(self.listing_status(), "available")

    def test_schedule_only_editable_by_buyer_before_approval(self):
        t = self.trx()
        path, data = f"transaksi/{t.id}/", {"catatan_buyer": "baju merah"}
        self.assertEqual(self.send(self.seller, "patch", path, data).status_code, 403)
        self.assertEqual(self.send(self.buyer, "patch", path, data).status_code, 200)
        self.set_status(self.seller, t, "DISETUJUI")
        self.assertEqual(self.send(self.buyer, "patch", path, data).status_code, 400)

    def test_review_rules(self):
        t = self.trx()
        data = {"transaksi": str(t.id), "reviewer": self.outsider.id, "reviewee": self.outsider.id,
                "rating": 5, "komentar": "Bagus"}
        self.assertEqual(self.send(self.buyer, "post", "ulasan/", data).status_code, 400)
        TransaksiCOD.objects.filter(pk=t.pk).update(status="SELESAI")
        self.assertEqual(self.send(self.outsider, "post", "ulasan/", data).status_code, 400)
        self.assertEqual(self.send(self.buyer, "post", "ulasan/", data).status_code, 201)
        self.assertEqual(self.send(self.buyer, "post", "ulasan/", data).status_code, 400)
        u = Ulasan.objects.get()
        self.assertEqual((u.reviewer, u.reviewee), (self.buyer, self.seller))
        self.assertEqual(self.send(self.outsider, "get", "ulasan/").json(), [])

    def test_only_admin_adds_cod_point(self):
        data = {"nama_lokasi": "Balairung", "latitude": "-6.368000", "longitude": "106.829000"}
        self.assertEqual(self.send(self.buyer, "post", "titik-cod/", data).status_code, 403)
        self.assertEqual(self.send(self.admin, "post", "titik-cod/", data).status_code, 201)
