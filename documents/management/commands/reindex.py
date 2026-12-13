from django.core.management.base import BaseCommand

from documents.models import Document
from documents.services import search


class Command(BaseCommand):
    help = "Hujenga upya index ya Elasticsearch kutoka kwenye hifadhidata (MySQL)."

    def add_arguments(self, parser):
        parser.add_argument("--recreate", action="store_true",
                            help="Futa index na uiunde upya (hutumika mipangilio ya analyzers ikibadilika).")

    def handle(self, *args, **opts):
        if not search.es_enabled():
            self.stderr.write("Elasticsearch imezimwa (ELASTICSEARCH_ENABLED=0).")
            return
        try:
            search.ensure_index(recreate=opts["recreate"])
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"Haiwezi kuunganisha na Elasticsearch: {exc}"))
            return
        ok = bad = 0
        for doc in Document.objects.select_related("category").iterator():
            if search.index_document(doc):
                ok += 1
            else:
                bad += 1
        self.stdout.write(self.style.SUCCESS(f"Imeorodheshwa: {ok}, imeshindikana: {bad}"))
