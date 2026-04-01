from django import forms


_input = {
    "class": "reg-input",
    "style": (
        "width:100%;padding:0.65rem 0.85rem;border:1px solid #2d3a4d;"
        "border-radius:10px;background:#0f1419;color:#e7edf4;font-size:1rem;"
    ),
}


class RegisterForm(forms.Form):
    username = forms.CharField(
        label="Имя пользователя",
        min_length=3,
        max_length=150,
        widget=forms.TextInput(attrs={**_input, "autocomplete": "username"}),
    )
    password1 = forms.CharField(
        label="Пароль",
        min_length=8,
        widget=forms.PasswordInput(attrs={**_input, "autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Пароль ещё раз",
        widget=forms.PasswordInput(attrs={**_input, "autocomplete": "new-password"}),
    )

    def clean(self):
        data = super().clean()
        if not data:
            return data
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Пароли не совпадают")
        return data


class LoginForm(forms.Form):
    username = forms.CharField(
        label="Имя пользователя",
        widget=forms.TextInput(attrs={**_input, "autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(
            attrs={**_input, "autocomplete": "current-password"},
            render_value=False,
        ),
    )
