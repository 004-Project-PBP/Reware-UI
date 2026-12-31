from django.contrib.auth import get_user_model
from django.test import TestCase

from main.models import Brand, Category

from .models import Listing

User = get_user_model()
URL = "/lapak/api/listings/"


class ListingApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user("seller")
        cls.seller.profile.role = "seller"
        cls.seller.profile.save()
        cls.buyer = User.objects.create_user("buyer")
        cls.brand = Brand.objects.create(name="Merek Tes")
        cls.category, _ = Category.objects.get_or_create(name="Atasan")

    def post(self, user, **extra):
        self.client.force_login(user)
        return self.client.post(URL, {
            "title": "Kaos", "brand": self.brand.id, "category": self.category.id,
            "price": 75000, "stock": 1, "cod_point": "Stasiun UI", **extra,
        }, content_type="application/json")

    def test_seller_listing_appears_in_catalog(self):
        self.assertEqual(self.post(self.seller).status_code, 201)
        self.client.logout()
        item = self.client.get("/katalog/api/items/").json()[0]
        self.assertEqual((item["name"], item["brand"], item["price"]), ("Kaos", "Merek Tes", 75000))

    def test_buyer_cannot_create(self):
        self.assertEqual(self.post(self.buyer).status_code, 403)
        self.assertFalse(Listing.objects.exists())

    def test_anonymous_can_read_but_not_create(self):
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.client.post(URL, {}).status_code, 403)

    def test_zero_price_and_stock_are_rejected(self):
        self.assertIn("price", self.post(self.seller, price=0).json())
        self.assertIn("stock", self.post(self.seller, stock=0).json())
