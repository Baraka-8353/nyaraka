from django.contrib import admin

from .models import Category, Document


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name", "keywords")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "file_type", "visibility", "indexed", "uploaded_by", "created_at")
    list_filter = ("file_type", "visibility", "category", "indexed")
    search_fields = ("title", "reference_number")
    readonly_fields = ("extracted_text",)
