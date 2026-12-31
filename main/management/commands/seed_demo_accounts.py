import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from discovery.models import Item
from listings.management.commands.seed_listings import SEED_SELLERS
from listings.models import Listing
from main.models import Brand
from transaksi.models import TitikCOD

User = get_user_model()

ACCOUNTS = [
    ("demo.seller@ui.ac.id", "seller", "Demo Seller", "DEMO_SELLER_PASSWORD"),
    ("demo.buyer@ui.ac.id", "buyer", "Demo Buyer", "DEMO_BUYER_PASSWORD"),
]

# Koordinat perkiraan
TITIK_COD = [
    ("Stasiun UI", "-6.360800", "106.831700"),
    ("Perpustakaan Pusat", "-6.365200", "106.829600"),
    ("Balairung", "-6.368000", "106.829000"),
]

LISTINGS = [
    ("Uniqlo Oversized Tee", 85000, 199000, "M"),
    ("Erigo Denim Jacket", 160000, 349000, "L"),
    ("Zara Linen Shirt", 150000, 399000, "S"),
]


class Command(BaseCommand):
    help = "Buat akun demo buyer dan seller. Password dibaca dari environment."

    def handle(self, *args, **options):
        missing = [env for *_, env in ACCOUNTS if not os.getenv(env)]
        if missing:
            raise CommandError(f"Environment variable belum diisi: {', '.join(missing)}")

        users = {}
        for email, role, name, env in ACCOUNTS:
            # Login memakai email sebagai username.
            user, _ = User.objects.get_or_create(username=email, defaults={"email": email})
            user.set_password(os.environ[env])
            user.save()
            user.profile.role = role
            user.profile.display_name = name
            user.profile.save()
            users[role] = user

        for name, lat, lng in TITIK_COD:
            TitikCOD.objects.get_or_create(
                nama_lokasi=name, defaults={"latitude": lat, "longitude": lng}
            )

        for title, price, retail, size in LISTINGS:
            brand = Brand.objects.filter(name__istartswith=title.split()[0]).first()
            listing, _ = Listing.objects.get_or_create(
                seller=users["seller"], title=title,
                defaults={
                    "price": price, "retail_price": retail, "size": size,
                    "brand": brand,
                    "category": brand.categories.first() if brand else None,
                    "cod_point": "Stasiun UI",
                },
            )
            Item.mirror_of(listing)

        # Password akun seed_listings tertulis di repo, jadi matikan login-nya.
        for user in User.objects.filter(username__in=SEED_SELLERS):
            user.set_unusable_password()
            user.save(update_fields=["password"])
            user.profile.role = "seller"
            user.profile.save(update_fields=["role"])

        self.stdout.write(self.style.SUCCESS("Akun demo siap."))
