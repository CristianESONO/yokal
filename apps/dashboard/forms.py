from django import forms
from django.contrib.auth.models import User
from django.db.models import Q


class ProfileUpdateForm(forms.Form):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    phone_prefix = forms.CharField(max_length=10, required=False)
    phone_number = forms.CharField(max_length=20, required=False)


class EmailUpdateForm(forms.Form):
    new_email = forms.EmailField(required=True)
    current_password = forms.CharField(widget=forms.PasswordInput, required=True)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_new_email(self):
        new_email = self.cleaned_data['new_email'].strip().lower()
        if new_email == self.user.email.lower():
            raise forms.ValidationError("Cette adresse email est déjà votre adresse actuelle.")

        if User.objects.filter(Q(email__iexact=new_email) | Q(username__iexact=new_email)).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError("Cette adresse email est déjà utilisée par un autre compte.")
        return new_email

    def clean_current_password(self):
        current_password = self.cleaned_data['current_password']
        if not self.user.check_password(current_password):
            raise forms.ValidationError("Le mot de passe actuel est incorrect.")
        return current_password


class PasswordUpdateForm(forms.Form):
    current_password = forms.CharField(widget=forms.PasswordInput, required=True)
    new_password = forms.CharField(widget=forms.PasswordInput, min_length=6, required=True)
    confirm_password = forms.CharField(widget=forms.PasswordInput, min_length=6, required=True)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_current_password(self):
        current_password = self.cleaned_data['current_password']
        if not self.user.check_password(current_password):
            raise forms.ValidationError("Le mot de passe actuel est incorrect.")
        return current_password

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get('new_password')
        confirm_password = cleaned_data.get('confirm_password')

        if new_password and confirm_password and new_password != confirm_password:
            raise forms.ValidationError("Les nouveaux mots de passe ne correspondent pas.")
        return cleaned_data
