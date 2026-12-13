import os

from django import forms
from django.conf import settings

from .models import Category, Document
from .services.pipeline import detect_type


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["file", "title", "reference_number", "category", "visibility", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        help_texts = {
            "title": "Acha wazi ili itumike jina la faili.",
            "category": "Acha wazi ili mfumo upendekeze kundi kutokana na maudhui.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].required = False
        self.fields["category"].required = False
        self.fields["category"].empty_label = "— Mfumo upendekeze kiotomatiki —"
        self.fields["file"].widget.attrs["accept"] = ".pdf,.docx"

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not detect_type(f.name):
            raise forms.ValidationError("Aina ya faili hairuhusiwi. Pakia PDF (.pdf) au Word (.docx) tu.")
        limit = settings.MAX_UPLOAD_MB * 1024 * 1024
        if f.size > limit:
            raise forms.ValidationError(f"Faili ni kubwa kuliko MB {settings.MAX_UPLOAD_MB}.")
        head = f.read(8)
        f.seek(0)
        kind = detect_type(f.name)
        if kind == Document.PDF and not head.startswith(b"%PDF"):
            raise forms.ValidationError("Faili hili si PDF halali.")
        if kind == Document.DOCX and not head.startswith(b"PK"):
            raise forms.ValidationError("Faili hili si Word (.docx) halali. Faili za .doc za zamani hazikubaliki.")
        return f

    def clean(self):
        data = super().clean()
        f = data.get("file")
        if f and not data.get("title"):
            base = os.path.splitext(f.name)[0].replace("_", " ").replace("-", " ").strip()
            data["title"] = base[:255] or "Nyaraka"
        return data


class DocumentEditForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["title", "reference_number", "category", "visibility", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description", "keywords"]
        widgets = {"keywords": forms.Textarea(attrs={"rows": 3})}
