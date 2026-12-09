from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from main.models import Brand


class BrandAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="test-password")
        self.verified_brand = Brand.objects.create(
            name="Uniqlo",
            brand_type="Fast Fashion",
            retail_price_min=150000,
            retail_price_max=799000,
            is_verified=True,
        )
        self.unverified_brand = Brand.objects.create(
            name="PendingBrand",
            brand_type="Lokal",
            is_verified=False,
        )

        self.list_url = reverse("main:brand-list")
        self.detail_url = reverse("main:brand-detail", args=[self.verified_brand.id])
        self.follow_url = reverse("main:brand-follow", args=[self.verified_brand.id])
        self.suggest_url = reverse("main:brand-suggestion-list")

    def test_list_returns_only_verified_brands(self):
        res = self.client.get(self.list_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [b["name"] for b in res.data]
        self.assertIn("Uniqlo", names)
        self.assertNotIn("PendingBrand", names)

    def test_detail_includes_retail_prices(self):
        res = self.client.get(self.detail_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["retail_price_min"], 150000)
        self.assertEqual(res.data["retail_price_max"], 799000)

    def test_follow_requires_auth_and_toggles(self):
        res = self.client.post(self.follow_url)
        self.assertIn(res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        self.client.force_authenticate(user=self.user)
        res = self.client.post(self.follow_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["is_followed"])
        self.assertEqual(res.data["follower_count"], 1)

        res = self.client.post(self.follow_url)
        self.assertFalse(res.data["is_followed"])
        self.assertEqual(res.data["follower_count"], 0)

    def test_brand_suggestion_creates_unverified_brand(self):
        self.client.force_authenticate(user=self.user)
        payload = {
            "name": "Erigo",
            "brand_type": "Lokal",
            "retail_price_min": 100000,
            "retail_price_max": 350000,
        }
        res = self.client.post(self.suggest_url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        created = Brand.objects.get(name="Erigo")
        self.assertFalse(created.is_verified)
        self.assertEqual(created.submitted_by, self.user)