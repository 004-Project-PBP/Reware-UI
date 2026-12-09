from django.db import migrations

CATEGORIES = ['Atasan', 'Bawahan', 'Outerwear', 'Sepatu', 'Aksesori']


def seed(apps, schema_editor):
    Category = apps.get_model('main', 'Category')
    for name in CATEGORIES:
        Category.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [('main', '0005_merge_20261209_1815')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
