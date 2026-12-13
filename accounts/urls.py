from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

urlpatterns = [
    path("ingia/", auth_views.LoginView.as_view(template_name="accounts/login.html",
                                                redirect_authenticated_user=True), name="login"),
    path("toka/", auth_views.LogoutView.as_view(), name="logout"),
    path("nenosiri/", auth_views.PasswordChangeView.as_view(
        template_name="accounts/password_change.html", success_url=reverse_lazy("home")),
        name="password_change"),
    path("watumiaji/", views.user_list, name="user_list"),
    path("watumiaji/mpya/", views.user_create, name="user_create"),
    path("watumiaji/<int:pk>/hariri/", views.user_edit, name="user_edit"),
]
