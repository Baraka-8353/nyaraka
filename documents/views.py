import mimetypes

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.models import ADMIN, OFFICER
from accounts.permissions import RoleRequiredMixin, role_required

from .forms import CategoryForm, DocumentEditForm, DocumentUploadForm
from .models import Category, Document, can_modify
from .services import pipeline, search


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


@login_required
def home(request):
    docs = Document.objects.visible_to(request.user)
    by_category = (docs.values("category_id", "category__name").annotate(n=Count("id")).order_by("-n")[:8])
    return render(request, "documents/home.html", {
        "total": docs.count(),
        "recent": docs.select_related("category")[:6],
        "by_category": by_category,
        "categories": Category.objects.all(),
    })


@login_required
def search_view(request):
    q = request.GET.get("q", "").strip()
    mode = request.GET.get("mode", "keyword")
    if mode not in ("keyword", "title"):
        mode = "keyword"
    category = request.GET.get("category") or None
    file_type = request.GET.get("type") or None
    if file_type not in (None, "pdf", "docx"):
        file_type = None
    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except ValueError:
        page = 1
    outcome = None
    if q:
        outcome = search.run_search(q, mode, request.user, category, file_type, page)
    return render(request, "documents/search.html", {
        "q": q, "mode": mode, "category": category, "file_type": file_type,
        "categories": Category.objects.all(), "outcome": outcome,
    })


@login_required
def suggest(request):
    return JsonResponse({"suggestions": search.suggest_titles(request.GET.get("q", ""), request.user)})


@login_required
def document_list(request):
    docs = Document.objects.visible_to(request.user).select_related("category", "uploaded_by")
    category = request.GET.get("category")
    file_type = request.GET.get("type")
    if category == "none":
        docs = docs.filter(category__isnull=True)
    elif category:
        docs = docs.filter(category_id=category)
    if file_type in ("pdf", "docx"):
        docs = docs.filter(file_type=file_type)
    page = Paginator(docs, 15).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "documents/list.html", {
        "page_obj": page, "categories": Category.objects.all(),
        "category": category, "file_type": file_type, "qs": params.urlencode(),
    })


@role_required(ADMIN, OFFICER)
def document_upload(request):
    form = DocumentUploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        doc = form.save(commit=False)
        upload = form.cleaned_data["file"]
        doc.original_filename = upload.name
        doc.file_type = pipeline.detect_type(upload.name)
        doc.file_size = upload.size
        doc.uploaded_by = request.user
        doc.save()
        pipeline.process_document(doc)
        doc.refresh_from_db()
        note = ""
        if doc.auto_categorized:
            note = f" Kundi lililopendekezwa kiotomatiki: «{doc.category}»."
        if not doc.extracted_text:
            messages.warning(request, "Nyaraka imehifadhiwa lakini hakuna maandishi yaliyopatikana "
                                      "(huenda ni picha iliyoskaniwa). Utafutaji kwa maneno ya ndani hautafanya kazi.")
        if not doc.indexed:
            messages.warning(request, "Nyaraka imehifadhiwa; kuiweka kwenye index ya utafutaji kumeshindikana "
                                      "kwa sasa. Msimamizi anaweza kuendesha «reindex» baadaye.")
        messages.success(request, f"Nyaraka «{doc.title}» imepakiwa.{note}")
        return redirect(doc)
    return render(request, "documents/upload.html", {"form": form, "max_mb": settings.MAX_UPLOAD_MB})


@login_required
def document_detail(request, pk):
    doc = get_object_or_404(Document.objects.visible_to(request.user).select_related("category", "uploaded_by"), pk=pk)
    return render(request, "documents/detail.html", {
        "doc": doc, "can_modify": can_modify(request.user, doc),
        "preview": doc.extracted_text[:4000],
        "truncated": len(doc.extracted_text) > 4000,
    })


@login_required
def document_file(request, pk):
    doc = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    try:
        fh = doc.file.open("rb")
    except FileNotFoundError:
        raise Http404("Faili halipatikani kwenye hifadhi.")
    download = request.GET.get("download") == "1"
    ctype = mimetypes.guess_type(doc.original_filename or doc.file.name)[0] or "application/octet-stream"
    return FileResponse(fh, as_attachment=download or doc.file_type != Document.PDF,
                        filename=doc.original_filename or doc.file.name.rsplit("/", 1)[-1], content_type=ctype)


@login_required
def document_edit(request, pk):
    doc = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    if not can_modify(request.user, doc):
        return permission_denied(request)
    form = DocumentEditForm(request.POST or None, instance=doc)
    if request.method == "POST" and form.is_valid():
        doc = form.save(commit=False)
        if "category" in form.changed_data:
            doc.auto_categorized = False
        doc.save()
        search.index_document(doc)
        messages.success(request, "Mabadiliko yamehifadhiwa.")
        return redirect(doc)
    return render(request, "documents/edit.html", {"form": form, "doc": doc})


@login_required
def document_delete(request, pk):
    doc = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    if not can_modify(request.user, doc):
        return permission_denied(request)
    if request.method == "POST":
        pk_, title = doc.pk, doc.title
        doc.file.delete(save=False)
        doc.delete()
        search.delete_from_index(pk_)
        messages.success(request, f"Nyaraka «{title}» imefutwa.")
        return redirect("document_list")
    return render(request, "documents/confirm_delete.html", {"object": doc, "kind": "nyaraka"})


# ------------------------------------------------------------------ Makundi (Admin tu)
class CategoryMixin(RoleRequiredMixin):
    allowed_roles = (ADMIN,)
    model = Category
    success_url = reverse_lazy("category_list")


class CategoryList(RoleRequiredMixin, ListView):
    allowed_roles = (ADMIN, OFFICER)
    template_name = "documents/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        return Category.objects.annotate(n=Count("documents"))


class CategoryCreate(CategoryMixin, CreateView):
    form_class = CategoryForm
    template_name = "documents/category_form.html"
    extra_context = {"title": "Kundi jipya"}


class CategoryUpdate(CategoryMixin, UpdateView):
    form_class = CategoryForm
    template_name = "documents/category_form.html"
    extra_context = {"title": "Hariri kundi"}


class CategoryDelete(CategoryMixin, DeleteView):
    template_name = "documents/confirm_delete.html"
    extra_context = {"kind": "kundi"}
