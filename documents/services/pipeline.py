"""Mtiririko wa kuchakata nyaraka mpya: kutoa maandishi -> kupanga kundi -> kuweka kwenye index."""
import os

from documents.models import Category, Document
from . import classify, extract, search


def detect_type(filename):
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    return {"pdf": Document.PDF, "docx": Document.DOCX}.get(ext)


def process_document(doc: Document):
    """Soma faili lililohifadhiwa, jaza maandishi/idadi ya kurasa, pendekeza kundi, kisha u-index."""
    with doc.file.open("rb") as fh:
        data = fh.read()
    result = extract.extract_text(data, doc.file_type)
    doc.extracted_text = result.text
    doc.page_count = result.pages
    doc.used_ocr = result.used_ocr
    if doc.category_id is None:
        category, _score = classify.suggest_category(doc.title, doc.extracted_text, Category.objects.all())
        if category:
            doc.category = category
            doc.auto_categorized = True
    doc.save()
    search.index_document(doc)
    return doc
