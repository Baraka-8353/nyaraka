from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("tafuta/", views.search_view, name="search"),
    path("api/mapendekezo/", views.suggest, name="suggest"),
    path("nyaraka/", views.document_list, name="document_list"),
    path("nyaraka/pakia/", views.document_upload, name="document_upload"),
    path("nyaraka/<int:pk>/", views.document_detail, name="document_detail"),
    path("nyaraka/<int:pk>/faili/", views.document_file, name="document_file"),
    path("nyaraka/<int:pk>/hariri/", views.document_edit, name="document_edit"),
    path("nyaraka/<int:pk>/futa/", views.document_delete, name="document_delete"),
    path("makundi/", views.CategoryList.as_view(), name="category_list"),
    path("makundi/mapya/", views.CategoryCreate.as_view(), name="category_create"),
    path("makundi/<int:pk>/hariri/", views.CategoryUpdate.as_view(), name="category_update"),
    path("makundi/<int:pk>/futa/", views.CategoryDelete.as_view(), name="category_delete"),
]
