from django.conf import settings
from django.db import models
from django.urls import reverse

from accounts.models import ADMIN, OFFICER, user_role


class Category(models.Model):
    name = models.CharField("Jina la kundi", max_length=120, unique=True)
    description = models.CharField("Maelezo", max_length=255, blank=True)
    keywords = models.TextField(
        "Maneno muhimu", blank=True,
        help_text="Yatenganishwe kwa koma. Hutumika kupendekeza kundi kiotomatiki wakati wa kupakia nyaraka.")

    class Meta:
        ordering = ["name"]
        verbose_name = "Kundi"
        verbose_name_plural = "Makundi"

    def __str__(self):
        return self.name

    @property
    def keyword_list(self):
        return [k.strip().lower() for k in self.keywords.split(",") if k.strip()]


class DocumentQuerySet(models.QuerySet):
    def visible_to(self, user):
        if user_role(user) in (ADMIN, OFFICER):
            return self
        return self.filter(visibility=Document.PUBLIC)


class Document(models.Model):
    PUBLIC, RESTRICTED = "public", "restricted"
    VISIBILITY = [
        (PUBLIC, "Wazi kwa watumiaji wote walioingia"),
        (RESTRICTED, "Siri: maafisa na wasimamizi tu"),
    ]
    PDF, DOCX = "pdf", "docx"
    TYPES = [(PDF, "PDF"), (DOCX, "Word (DOCX)")]

    title = models.CharField("Jina la nyaraka", max_length=255)
    reference_number = models.CharField("Namba ya kumbukumbu", max_length=100, blank=True)
    description = models.TextField("Maelezo mafupi", blank=True)
    category = models.ForeignKey(Category, verbose_name="Kundi", null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="documents")
    visibility = models.CharField("Usiri", max_length=12, choices=VISIBILITY, default=PUBLIC)

    file = models.FileField("Faili", upload_to="documents/%Y/%m/")
    original_filename = models.CharField(max_length=255, blank=True)
    file_type = models.CharField(max_length=5, choices=TYPES)
    file_size = models.PositiveBigIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)

    extracted_text = models.TextField(blank=True)
    used_ocr = models.BooleanField(default=False)
    auto_categorized = models.BooleanField(default=False)
    indexed = models.BooleanField(default=False)

    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                    related_name="uploaded_documents")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = DocumentQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Nyaraka"
        verbose_name_plural = "Nyaraka"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("document_detail", args=[self.pk])

    @property
    def size_display(self):
        size = float(self.file_size)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024

    @property
    def is_restricted(self):
        return self.visibility == self.RESTRICTED


def can_modify(user, document):
    role = user_role(user)
    return role == ADMIN or (role == OFFICER and document.uploaded_by_id == user.id)
