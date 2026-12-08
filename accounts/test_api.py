from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from accounts.models import FavoriteBrand
from main.catalog import BRANDS

PASSWORD = "kopi-susu-2024"


class AuthApiTest(APITestCase):
    def setUp(self):
        # The Flutter app sends no CSRF token, so the test client checks for it like a browser would
        self.client = APIClient(enforce_csrf_checks=True)

    def test_register(self):
        response = self.client.post(reverse("accounts:api_register"), {
            "full_name": "John PBP", "email": "John@ui.ac.id", "role": "seller", "password": PASSWORD,
        }, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["email"], "john@ui.ac.id")
        self.assertEqual(User.objects.get(username="john@ui.ac.id").profile.role, "seller")

    def test_register_rejects_non_ui_email(self):
        response = self.client.post(reverse("accounts:api_register"), {
            "full_name": "John", "email": "john@gmail.com", "role": "buyer", "password": PASSWORD,
        }, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_login_and_logout(self):
        User.objects.create_user(username="buyer@ui.ac.id", email="buyer@ui.ac.id", password=PASSWORD)

        response = self.client.post(reverse("accounts:api_login"), {"email": "Buyer@ui.ac.id", "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:api_profile")).status_code, 200)

        self.assertEqual(self.client.post(reverse("accounts:api_logout")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:api_profile")).status_code, 403)

    def test_login_wrong_password(self):
        User.objects.create_user(username="buyer@ui.ac.id", password=PASSWORD)
        response = self.client.post(reverse("accounts:api_login"), {"email": "buyer@ui.ac.id", "password": "salah"}, format="json")
        self.assertEqual(response.status_code, 401)


class ProfileApiTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="buyer@ui.ac.id", email="buyer@ui.ac.id", password=PASSWORD)
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.post(reverse("accounts:api_login"), {"email": "buyer@ui.ac.id", "password": PASSWORD}, format="json")

    def test_update_profile(self):
        response = self.client.patch(reverse("accounts:api_profile"), {"display_name": "Budi", "faculty": "FASILKOM"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.display_name, "Budi")

    def test_cannot_verify_self(self):
        self.client.patch(reverse("accounts:api_profile"), {"is_verified": True, "role": "seller"}, format="json")

        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.is_verified)
        self.assertEqual(self.user.profile.role, "buyer")

    def test_favorite_brands(self):
        brand = BRANDS[0]["name"]
        url = reverse("accounts:api_favorite_brands")

        response = self.client.post(url, {"brand": brand}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.post(url, {"brand": brand}, format="json").status_code, 400)
        self.assertEqual(self.client.get(url).data, [{"id": response.data["id"], "brand": brand}])

        delete_url = reverse("accounts:api_favorite_brand_delete", args=[response.data["id"]])
        self.assertEqual(self.client.delete(delete_url).status_code, 204)
        self.assertFalse(FavoriteBrand.objects.exists())

    def test_cannot_delete_other_users_brand(self):
        other = User.objects.create_user(username="other@ui.ac.id", password=PASSWORD)
        favorite = FavoriteBrand.objects.create(user=other, brand=BRANDS[0]["name"])

        response = self.client.delete(reverse("accounts:api_favorite_brand_delete", args=[favorite.pk]))
        self.assertEqual(response.status_code, 404)
