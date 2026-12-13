from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import validate_password

from .models import Profile

User = get_user_model()


class ProfileFieldsMixin(forms.Form):
    role = forms.ChoiceField(label="Jukumu", choices=Profile.ROLES)
    department = forms.CharField(label="Idara / Kitengo", max_length=120, required=False)
    phone = forms.CharField(label="Simu", max_length=30, required=False)


class UserCreateForm(ProfileFieldsMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")
        labels = {"username": "Jina la mtumiaji", "first_name": "Jina la kwanza",
                  "last_name": "Jina la ukoo", "email": "Barua pepe"}

    field_order = ["username", "first_name", "last_name", "email", "role",
                   "department", "phone", "password1", "password2"]

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            profile = user.profile
            profile.role = self.cleaned_data["role"]
            profile.department = self.cleaned_data["department"]
            profile.phone = self.cleaned_data["phone"]
            profile.save()
        return user


class UserEditForm(ProfileFieldsMixin, forms.ModelForm):
    new_password = forms.CharField(
        label="Nenosiri jipya (acha wazi kama halibadilishwi)",
        required=False, widget=forms.PasswordInput(render_value=False),
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "is_active")
        labels = {"first_name": "Jina la kwanza", "last_name": "Jina la ukoo",
                  "email": "Barua pepe", "is_active": "Akaunti inatumika"}

    field_order = ["first_name", "last_name", "email", "role", "department",
                   "phone", "is_active", "new_password"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        profile = self.instance.profile
        self.fields["role"].initial = profile.role
        self.fields["department"].initial = profile.department
        self.fields["phone"].initial = profile.phone

    def clean_new_password(self):
        pw = self.cleaned_data.get("new_password")
        if pw:
            validate_password(pw, self.instance)
        return pw

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            if self.cleaned_data.get("new_password"):
                user.set_password(self.cleaned_data["new_password"])
                user.save()
            profile = user.profile
            profile.role = self.cleaned_data["role"]
            profile.department = self.cleaned_data["department"]
            profile.phone = self.cleaned_data["phone"]
            profile.save()
        return user
