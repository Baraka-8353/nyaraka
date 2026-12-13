"""
Utafutaji wa nyaraka.

Injini kuu ni Elasticsearch (imejengwa juu ya Apache Lucene). Mipangilio ya "advanced" ya Lucene
inayotumika hapa:
  * custom analyzers (lowercase, asciifolding, stopwords za Kiswahili na Kiingereza, stemmer)
  * synonym_graph wakati wa kutafuta (mf. "bajeti" = "budget")
  * edge_ngram kwa utafutaji wa jina la nyaraka na mapendekezo (autocomplete)
  * BM25 yenye vigezo k1/b vinavyoweza kurekebishwa
  * fuzzy matching, phrase boosting, highlighting
Ikiwa Elasticsearch haipatikani, mfumo hurudi kwenye utafutaji wa kawaida wa hifadhidata (MySQL)
ili kazi isisimame.
"""
import html
import logging
import math
import re

from django.conf import settings
from django.db.models import Q

from documents.models import Document

logger = logging.getLogger("documents")

PAGE_SIZE = 10

SW_STOPWORDS = [
    "na", "ya", "wa", "kwa", "katika", "ni", "za", "la", "cha", "vya", "hii", "huu", "hizi", "hiyo",
    "kama", "au", "pia", "hadi", "kwamba", "yake", "wake", "zake", "yao", "wao", "kuwa", "kila",
    "huo", "hizo", "ili", "lakini", "bali", "sana", "tu", "ndani", "juu", "baada", "kabla",
]
SYNONYMS = [
    "bajeti, budget",
    "mkataba, contract, agreement",
    "sheria, law, act",
    "ripoti, taarifa, report",
    "barua, letter",
    "serikali, government",
    "mshahara, salary, wage",
    "zabuni, tender",
    "ardhi, land",
    "afya, health",
    "elimu, education",
    "mwalimu, teacher",
]

INDEX_SETTINGS = {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
        "filter": {
            "sw_stop": {"type": "stop", "stopwords": SW_STOPWORDS},
            "en_stop": {"type": "stop", "stopwords": "_english_"},
            "en_stemmer": {"type": "stemmer", "language": "light_english"},
            "edge_2_15": {"type": "edge_ngram", "min_gram": 2, "max_gram": 15},
            "gov_synonyms": {"type": "synonym_graph", "synonyms": SYNONYMS, "lenient": True},
        },
        "analyzer": {
            "doc_text": {"type": "custom", "tokenizer": "standard",
                         "filter": ["lowercase", "asciifolding", "sw_stop", "en_stop"]},
            "doc_text_search": {"type": "custom", "tokenizer": "standard",
                                "filter": ["lowercase", "asciifolding", "sw_stop", "en_stop", "gov_synonyms"]},
            "doc_text_en": {"type": "custom", "tokenizer": "standard",
                            "filter": ["lowercase", "asciifolding", "en_stop", "en_stemmer"]},
            "title_edge": {"type": "custom", "tokenizer": "standard",
                           "filter": ["lowercase", "asciifolding", "edge_2_15"]},
            "title_search": {"type": "custom", "tokenizer": "standard",
                             "filter": ["lowercase", "asciifolding"]},
        },
        "normalizer": {"lower": {"type": "custom", "filter": ["lowercase", "asciifolding"]}},
    },
    "similarity": {"doc_bm25": {"type": "BM25", "k1": 1.2, "b": 0.75}},
}

INDEX_MAPPINGS = {
    "properties": {
        "title": {"type": "text", "analyzer": "doc_text", "search_analyzer": "doc_text_search",
                  "fields": {
                      "edge": {"type": "text", "analyzer": "title_edge", "search_analyzer": "title_search"},
                      "raw": {"type": "keyword", "normalizer": "lower"},
                  }},
        "reference_number": {"type": "text", "analyzer": "title_search"},
        "description": {"type": "text", "analyzer": "doc_text", "search_analyzer": "doc_text_search"},
        "content": {"type": "text", "analyzer": "doc_text", "search_analyzer": "doc_text_search",
                    "similarity": "doc_bm25",
                    "fields": {"en": {"type": "text", "analyzer": "doc_text_en"}}},
        "category_id": {"type": "keyword"},
        "category_name": {"type": "keyword"},
        "file_type": {"type": "keyword"},
        "visibility": {"type": "keyword"},
        "uploaded_by": {"type": "keyword"},
        "created_at": {"type": "date"},
    }
}

_client = None
_index_ready = False


# ------------------------------------------------------------------ Elasticsearch plumbing
def es_enabled():
    return bool(settings.ELASTICSEARCH["ENABLED"])


def index_name():
    return settings.ELASTICSEARCH["INDEX"]


def get_client():
    global _client
    if _client is None:
        from elasticsearch import Elasticsearch
        _client = Elasticsearch(settings.ELASTICSEARCH["URL"], request_timeout=10, max_retries=1)
    return _client


def ensure_index(recreate=False):
    global _index_ready
    client = get_client()
    if recreate and client.indices.exists(index=index_name()):
        client.indices.delete(index=index_name())
        _index_ready = False
    if not _index_ready:
        if not client.indices.exists(index=index_name()):
            client.indices.create(index=index_name(), settings=INDEX_SETTINGS, mappings=INDEX_MAPPINGS)
        _index_ready = True


def build_body(doc):
    limit = settings.ELASTICSEARCH["MAX_INDEX_CHARS"]
    return {
        "title": doc.title,
        "reference_number": doc.reference_number,
        "description": doc.description,
        "content": (doc.extracted_text or "")[:limit],
        "category_id": str(doc.category_id) if doc.category_id else None,
        "category_name": doc.category.name if doc.category_id else None,
        "file_type": doc.file_type,
        "visibility": doc.visibility,
        "uploaded_by": str(doc.uploaded_by_id) if doc.uploaded_by_id else None,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
    }


def index_document(doc):
    """Huweka nyaraka kwenye index. Hurudisha True ikifanikiwa; haitupi kosa ili upakiaji usikwame."""
    if not es_enabled():
        return False
    try:
        ensure_index()
        get_client().index(index=index_name(), id=str(doc.pk), document=build_body(doc), refresh="wait_for")
        Document.objects.filter(pk=doc.pk).update(indexed=True)
        return True
    except Exception as exc:
        logger.warning("Imeshindwa ku-index nyaraka %s: %s", doc.pk, exc)
        Document.objects.filter(pk=doc.pk).update(indexed=False)
        return False


def delete_from_index(pk):
    if not es_enabled():
        return
    try:
        get_client().delete(index=index_name(), id=str(pk), refresh="wait_for")
    except Exception as exc:
        logger.info("Haikufutwa kwenye index (%s): %s", pk, exc)


# ------------------------------------------------------------------ Query building
def _filters(user, category, file_type):
    from accounts.models import ADMIN, OFFICER, user_role

    filters = []
    if user_role(user) not in (ADMIN, OFFICER):
        filters.append({"term": {"visibility": Document.PUBLIC}})
    if category:
        filters.append({"term": {"category_id": str(category)}})
    if file_type:
        filters.append({"term": {"file_type": file_type}})
    return filters


def build_query(text, mode, filters):
    if mode == "title":
        return {"bool": {
            "should": [
                {"match": {"title": {"query": text, "fuzziness": "AUTO", "boost": 2}}},
                {"match": {"title.edge": {"query": text, "operator": "and", "boost": 3}}},
                {"match_phrase": {"title": {"query": text, "boost": 5}}},
                {"match": {"reference_number": {"query": text, "boost": 4}}},
            ],
            "minimum_should_match": 1,
            "filter": filters,
        }}
    return {"bool": {
        "must": [{"multi_match": {
            "query": text,
            "fields": ["title^4", "reference_number^3", "description^2", "content", "content.en^0.5"],
            "type": "best_fields",
            "fuzziness": "AUTO",
            "prefix_length": 1,
            "minimum_should_match": "2<70%",
        }}],
        "should": [
            {"match_phrase": {"title": {"query": text, "boost": 5}}},
            {"match_phrase": {"content": {"query": text, "slop": 3, "boost": 2}}},
        ],
        "filter": filters,
    }}


HIGHLIGHT = {
    "pre_tags": ["<mark>"], "post_tags": ["<mark_end>"], "encoder": "html",
    "max_analyzed_offset": 900_000,
    "fields": {
        "content": {"fragment_size": 220, "number_of_fragments": 2},
        "title": {"number_of_fragments": 0},
    },
}


def _safe_mark(fragment):
    """Fragment tayari ime-escape-iwa na Elasticsearch (encoder=html); badilisha lebo zetu tu."""
    return fragment.replace("<mark_end>", "</mark>")


def _search_es(text, mode, user, category, file_type, page):
    from django.utils.safestring import mark_safe

    page = max(page, 1)
    resp = get_client().search(
        index=index_name(),
        query=build_query(text, mode, _filters(user, category, file_type)),
        highlight={**HIGHLIGHT, "pre_tags": ["<mark>"], "post_tags": ["<mark_end>"]},
        from_=(page - 1) * PAGE_SIZE,
        size=PAGE_SIZE,
        source=False,
        track_total_hits=True,
    )
    hits = resp["hits"]["hits"]
    total = resp["hits"]["total"]["value"]
    max_score = max((h["_score"] or 0 for h in hits), default=0) or 1
    docs = Document.objects.select_related("category").in_bulk([int(h["_id"]) for h in hits])
    results = []
    for h in hits:
        doc = docs.get(int(h["_id"]))
        if not doc:
            continue
        hl = h.get("highlight", {})
        snippets = [mark_safe(_safe_mark(s)) for s in hl.get("content", [])]
        title_html = mark_safe(_safe_mark(hl["title"][0])) if hl.get("title") else None
        results.append({"doc": doc, "score": h["_score"], "percent": max(1, round(100 * h["_score"] / max_score)),
                        "snippets": snippets, "title_html": title_html})
    return results, total


# ------------------------------------------------------------------ Fallback (database) search
def _terms(text):
    return [t for t in re.findall(r"\w+", text.lower(), flags=re.UNICODE) if len(t) > 1]


def make_snippet(text, terms, width=110):
    from django.utils.safestring import mark_safe

    if not text:
        return None
    low = text.lower()
    positions = [low.find(t) for t in terms if low.find(t) >= 0]
    start = max(min(positions) - width, 0) if positions else 0
    chunk = text[start:start + 2 * width + 40].replace("\n", " ")
    escaped = html.escape(chunk)
    for term in sorted(set(terms), key=len, reverse=True):
        escaped = re.sub(f"({re.escape(html.escape(term))})", r"<mark>\1</mark>", escaped, flags=re.IGNORECASE)
    prefix = "… " if start > 0 else ""
    return mark_safe(f"{prefix}{escaped} …")


def _search_db(text, mode, user, category, file_type, page):
    terms = _terms(text)
    if not terms:
        return [], 0
    qs = Document.objects.visible_to(user).select_related("category")
    if category:
        qs = qs.filter(category_id=category)
    if file_type:
        qs = qs.filter(file_type=file_type)
    for term in terms:
        if mode == "title":
            qs = qs.filter(Q(title__icontains=term) | Q(reference_number__icontains=term))
        else:
            qs = qs.filter(Q(title__icontains=term) | Q(description__icontains=term)
                           | Q(reference_number__icontains=term) | Q(extracted_text__icontains=term))
    scored = []
    for doc in qs[:500]:
        title_l, desc_l, text_l = doc.title.lower(), doc.description.lower(), doc.extracted_text.lower()
        score = sum(6 * title_l.count(t) + 2 * desc_l.count(t) + (0 if mode == "title" else text_l.count(t))
                    for t in terms)
        scored.append((score, doc))
    scored.sort(key=lambda s: (-s[0], -s[1].created_at.timestamp()))
    total = len(scored)
    top = scored[0][0] or 1 if scored else 1
    chosen = scored[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    results = []
    for score, doc in chosen:
        snippet = make_snippet(doc.extracted_text or doc.description, terms) if mode != "title" else None
        results.append({"doc": doc, "score": score, "percent": max(1, round(100 * score / top)),
                        "snippets": [snippet] if snippet else [], "title_html": None})
    return results, total


# ------------------------------------------------------------------ Public API
def run_search(text, mode="keyword", user=None, category=None, file_type=None, page=1):
    """Hurudisha dict: results, total, page, pages, engine."""
    mode = mode if mode in ("keyword", "title") else "keyword"
    engine = "db"
    results = total = None
    if es_enabled():
        try:
            ensure_index()
            results, total = _search_es(text, mode, user, category, file_type, page)
            engine = "elasticsearch"
        except Exception as exc:
            logger.warning("Elasticsearch imeshindwa, natumia hifadhidata: %s", exc)
    if results is None:
        results, total = _search_db(text, mode, user, category, file_type, page)
    pages = max(1, math.ceil(total / PAGE_SIZE))
    return {"results": results, "total": total, "page": page, "pages": pages, "engine": engine,
            "has_prev": page > 1, "has_next": page < pages}


def suggest_titles(text, user, limit=6):
    text = text.strip()
    if len(text) < 2:
        return []
    if es_enabled():
        try:
            ensure_index()
            resp = get_client().search(
                index=index_name(), size=limit, source=["title"],
                query={"bool": {"must": [{"match": {"title.edge": {"query": text, "operator": "and"}}}],
                                "filter": _filters(user, None, None)}})
            ids = [int(h["_id"]) for h in resp["hits"]["hits"]]
            docs = Document.objects.in_bulk(ids)
            return [{"id": i, "title": docs[i].title} for i in ids if i in docs]
        except Exception as exc:
            logger.info("Mapendekezo ya ES yameshindwa: %s", exc)
    qs = Document.objects.visible_to(user).filter(title__icontains=text)[:limit]
    return [{"id": d.pk, "title": d.title} for d in qs]
