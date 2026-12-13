import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import ADMIN, OFFICER, VIEWER
from documents.models import Category, Document
from documents.services import classify, extract

TMP_MEDIA = tempfile.mkdtemp()
NO_ES = {"ENABLED": False, "URL": "", "INDEX": "test", "MAX_INDEX_CHARS": 1000}
User = get_user_model()


def make_docx(*paragraphs):
    from docx import Document as W
    d = W()
    for p in paragraphs:
        d.add_paragraph(p)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_pdf(text):
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 800
    for line in text.split("\n"):
        c.drawString(72, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


class ExtractionTests(TestCase):
    def test_docx(self):
        r = extract.extract_text(make_docx("Bajeti ya mwaka 2025/26", "Matumizi ya serikali"), "docx")
        self.assertIn("Bajeti ya mwaka", r.text)
        self.assertGreaterEqual(r.pages, 1)

    @override_settings(OCR_ENABLED=False)
    def test_pdf(self):
        r = extract.extract_text(make_pdf("Mkataba wa ujenzi wa barabara\nMkandarasi: ABC"), "pdf")
        self.assertIn("Mkataba wa ujenzi", r.text)
        self.assertEqual(r.pages, 1)

    def test_corrupt_file_does_not_raise(self):
        self.assertEqual(extract.extract_text(b"not a real file", "pdf").text, "")


class ClassifyTests(TestCase):
    def test_picks_best_category(self):
        fin = Category.objects.create(name="Fedha", keywords="bajeti, mapato, matumizi")
        law = Category.objects.create(name="Sheria", keywords="sheria, kanuni")
        cat, score = classify.suggest_category("Bajeti ya wizara", "Mapato na matumizi ya mwaka", [fin, law])
        self.assertEqual(cat, fin)
        self.assertGreater(score, 0)

    def test_no_match_returns_none(self):
        fin = Category.objects.create(name="Fedha", keywords="bajeti")
        self.assertEqual(classify.suggest_category("Habari", "Hakuna neno linalolingana", [fin]), (None, 0))


@override_settings(MEDIA_ROOT=TMP_MEDIA, ELASTICSEARCH=NO_ES, OCR_ENABLED=False)
class WorkflowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.admin = User.objects.create_user("admin1", password="pass-12345", is_superuser=True)
        self.officer = User.objects.create_user("afisa", password="pass-12345")
        self.officer.profile.role = OFFICER
        self.officer.profile.save()
        self.viewer = User.objects.create_user("mtazamaji", password="pass-12345")
        Category.objects.create(name="Fedha na Bajeti", keywords="bajeti, mapato, matumizi")

    def upload(self, user, name="bajeti_2025.docx", data=None, **extra):
        self.client.force_login(user)
        data = data or make_docx("Bajeti ya serikali kwa mwaka 2025", "Mapato na matumizi ya wizara ya afya")
        payload = {"file": SimpleUploadedFile(name, data), "visibility": "public", "title": "", **extra}
        return self.client.post(reverse("document_upload"), payload)

    def test_officer_upload_extracts_and_categorizes(self):
        resp = self.upload(self.officer)
        doc = Document.objects.get()
        self.assertRedirects(resp, doc.get_absolute_url())
        self.assertEqual(doc.title, "bajeti 2025")
        self.assertEqual(doc.file_type, "docx")
        self.assertIn("matumizi", doc.extracted_text)
        self.assertEqual(doc.category.name, "Fedha na Bajeti")
        self.assertTrue(doc.auto_categorized)

    def test_pdf_upload(self):
        self.upload(self.officer, "mkataba.pdf", make_pdf("Mkataba wa zabuni ya ujenzi"))
        doc = Document.objects.get()
        self.assertEqual(doc.file_type, "pdf")
        self.assertIn("zabuni", doc.extracted_text)

    def test_viewer_cannot_upload(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("document_upload")).status_code, 403)

    def test_rejects_bad_extension_and_fake_pdf(self):
        self.upload(self.officer, "virus.exe", b"MZ....")
        self.upload(self.officer, "fake.pdf", b"this is not a pdf")
        self.assertEqual(Document.objects.count(), 0)

    def test_keyword_search_ranks_best_match_first(self):
        self.upload(self.officer, "a.docx", make_docx("Ripoti ya afya", "afya afya afya ya watoto"), title="Ripoti ya afya")
        self.upload(self.officer, "b.docx", make_docx("Barua ya kawaida", "ina neno afya mara moja"), title="Barua")
        self.client.force_login(self.viewer)
        resp = self.client.get(reverse("search"), {"q": "afya"})
        results = resp.context["outcome"]["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["doc"].title, "Ripoti ya afya")
        self.assertGreater(results[0]["percent"], results[1]["percent"])
        self.assertContains(resp, "<mark>")

    def test_title_search(self):
        self.upload(self.officer, "x.docx", make_docx("maudhui"), title="Mwongozo wa ukaguzi")
        self.client.force_login(self.viewer)
        resp = self.client.get(reverse("search"), {"q": "ukaguzi", "mode": "title"})
        self.assertEqual(resp.context["outcome"]["total"], 1)

    def test_restricted_documents_hidden_from_viewers(self):
        self.upload(self.officer, "siri.docx", make_docx("taarifa nyeti za siri"), visibility="restricted", title="Siri")
        doc = Document.objects.get()
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(doc.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(reverse("document_file", args=[doc.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("search"), {"q": "nyeti"}).context["outcome"]["total"], 0)
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse("search"), {"q": "nyeti"}).context["outcome"]["total"], 1)

    def test_officer_only_modifies_own_documents(self):
        self.upload(self.officer, "own.docx", make_docx("x"), title="Yangu")
        doc = Document.objects.get()
        other = User.objects.create_user("afisa2", password="pass-12345")
        other.profile.role = OFFICER
        other.profile.save()
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse("document_delete", args=[doc.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("document_delete", args=[doc.pk]))
        self.assertEqual(Document.objects.count(), 0)

    def test_login_required(self):
        self.client.logout()
        resp = self.client.get(reverse("search"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/akaunti/ingia/", resp["Location"])

    def test_admin_manages_users(self):
        self.client.force_login(self.admin)
        resp = self.client.post(reverse("user_create"), {
            "username": "mpya", "first_name": "Asha", "last_name": "Juma", "email": "a@x.go.tz",
            "role": OFFICER, "department": "TEHAMA", "phone": "", "password1": "Zxcv-9876-qw", "password2": "Zxcv-9876-qw"})
        self.assertRedirects(resp, reverse("user_list"))
        self.assertEqual(User.objects.get(username="mpya").profile.role, OFFICER)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("user_list")).status_code, 403)

    def test_suggest_endpoint(self):
        self.upload(self.officer, "x.docx", make_docx("maudhui"), title="Mpango wa Mwaka")
        self.client.force_login(self.viewer)
        data = self.client.get(reverse("suggest"), {"q": "Mpan"}).json()
        self.assertEqual(data["suggestions"][0]["title"], "Mpango wa Mwaka")


# ---------------------------------------------------------------------------
# Elasticsearch haiendeshwi kwenye majaribio haya; tunatumia mteja bandia
# kuthibitisha muundo wa maswali na usomaji wa majibu (highlight, alama, ruhusa).
# ---------------------------------------------------------------------------
import json
from unittest import mock

from documents.services import search as search_service

ES_ON = {"ENABLED": True, "URL": "http://es", "INDEX": "test", "MAX_INDEX_CHARS": 1000}


class FakeIndices:
    def exists(self, index): return True
    def create(self, **kw): pass
    def delete(self, **kw): pass


class FakeES:
    def __init__(self, hits): self.hits, self.calls, self.indices = hits, [], FakeIndices()
    def search(self, **kw):
        self.calls.append(kw)
        return {"hits": {"total": {"value": len(self.hits)}, "hits": self.hits}}
    def index(self, **kw): self.calls.append(("index", kw))


@override_settings(MEDIA_ROOT=TMP_MEDIA, ELASTICSEARCH=ES_ON)
class ElasticsearchLayerTests(TestCase):
    def setUp(self):
        self.viewer = User.objects.create_user("v", password="x")
        self.doc = Document.objects.create(title="Ripoti ya fedha", file_type="pdf", extracted_text="abc",
                                           file="documents/x.pdf", original_filename="x.pdf")
        search_service._index_ready = False

    def test_keyword_query_shape_and_result_parsing(self):
        fake = FakeES([{"_id": str(self.doc.pk), "_score": 7.5,
                        "highlight": {"content": ["jumla ya <mark>fedha</mark><mark_end> <script>x</script>"]}}])
        with mock.patch.object(search_service, "get_client", return_value=fake):
            out = search_service.run_search("fedha", "keyword", self.viewer)
        self.assertEqual(out["engine"], "elasticsearch")
        self.assertEqual(out["results"][0]["percent"], 100)
        self.assertIn("</mark>", str(out["results"][0]["snippets"][0]))
        body = fake.calls[0]
        json.dumps(body["query"])  # lazima iwe JSON halali
        # mtazamaji lazima apewe kichujio cha usiri
        self.assertIn({"term": {"visibility": "public"}}, body["query"]["bool"]["filter"])

    def test_title_query_uses_edge_field(self):
        q = search_service.build_query("ripo", "title", [])
        self.assertTrue(any("title.edge" in json.dumps(c) for c in q["bool"]["should"]))

    def test_falls_back_to_database_when_es_down(self):
        class Broken(FakeES):
            def search(self, **kw): raise ConnectionError("down")
        with mock.patch.object(search_service, "get_client", return_value=Broken([])):
            out = search_service.run_search("fedha", "keyword", self.viewer)
        self.assertEqual(out["engine"], "db")
        self.assertEqual(out["total"], 1)

    def test_index_settings_are_json_serializable(self):
        json.dumps(search_service.INDEX_SETTINGS)
        json.dumps(search_service.INDEX_MAPPINGS)


@override_settings(MEDIA_ROOT=TMP_MEDIA, ELASTICSEARCH=NO_ES, OCR_ENABLED=False)
class PageRenderTests(TestCase):
    """Kurasa zote kuu lazima zionyeshe bila kosa (HTTP 200)."""
    def test_all_pages_render(self):
        admin = User.objects.create_superuser("root", password="pass-12345")
        self.client.force_login(admin)
        cat = Category.objects.create(name="Fedha", keywords="bajeti")
        self.client.post(reverse("document_upload"), {
            "file": SimpleUploadedFile("b.docx", make_docx("bajeti bajeti")), "visibility": "public"})
        doc = Document.objects.get()
        pages = [reverse(n) for n in ("home", "search", "document_list", "document_upload", "category_list",
                                      "category_create", "user_list", "user_create", "password_change")]
        pages += [doc.get_absolute_url(), reverse("document_edit", args=[doc.pk]),
                  reverse("document_delete", args=[doc.pk]), reverse("category_update", args=[cat.pk]),
                  reverse("category_delete", args=[cat.pk]), reverse("user_edit", args=[admin.pk]),
                  reverse("search") + "?q=bajeti", reverse("document_file", args=[doc.pk])]
        for url in pages:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
