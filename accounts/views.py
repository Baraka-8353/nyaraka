from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q

from .forms import UserCreateForm, UserEditForm
from .models import ADMIN
from .permissions import role_required

User = get_user_model()


@role_required(ADMIN)
def user_list(request):
    q = request.GET.get("q", "").strip()
    users = User.objects.select_related("profile").order_by("username")
    if q:
        users = users.filter(Q(username__icontains=q) | Q(first_name__icontains=q)
                             | Q(last_name__icontains=q) | Q(profile__department__icontains=q))
    return render(request, "accounts/user_list.html", {"users": users, "q": q})


@role_required(ADMIN)
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"Mtumiaji «{user.username}» ameundwa.")
        return redirect("user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": "Mtumiaji mpya"})


@role_required(ADMIN)
def user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = UserEditForm(request.POST or None, instance=target)
    if request.method == "POST" and form.is_valid():
        if target == request.user and not form.cleaned_data["is_active"]:
            form.add_error("is_active", "Huwezi kuzima akaunti yako mwenyewe.")
        elif target == request.user and form.cleaned_data["role"] != ADMIN and not target.is_superuser:
            form.add_error("role", "Huwezi kujishushia jukumu la usimamizi.")
        else:
            form.save()
            messages.success(request, f"Taarifa za «{target.username}» zimehifadhiwa.")
            return redirect("user_list")
    return render(request, "accounts/user_form.html",
                  {"form": form, "title": f"Hariri: {target.username}", "target": target})
