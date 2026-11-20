from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from plasmids import importers

class Command(BaseCommand):
    help = "Imports the public collections, correspondences and the initial template."

    def handle(self, *args, **options):
        base = Path(settings.BASE_DIR)/"data"/"public"
        mapping = {}
        for csv_path in sorted((base/"correspondences").glob("*.csv")):
            rows = importers.import_correspondence(csv_path)

            self.stdout.write(f"correspondence {csv_path.name}: {len(rows)} rows")

            for k, v in rows.items():
                if k not in mapping or (v[1] and not mapping[k][1]):
                    mapping[k]=v
        for folder in ("pYTK", "pYS"):
            collection = importers.import_collection(base/folder, name=folder, mapper = mapping)
            self.stdout.write(self.style.SUCCESS(f"{folder}: {collection.entries.count()} plasmids"))

        xlsx = base / "templates" / "Campaign_display_L1.xlsx"
        if xlsx.exists():
            importers.import_template(xlsx)
            self.stdout.write(self.style.SUCCESS(f"template: {xlsx.name}"))
        else:
            self.stderr.write(f"missing: {xlsx}")