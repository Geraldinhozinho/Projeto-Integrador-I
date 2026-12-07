



from django import forms

class LoginForm(forms.Form):

    matricula = forms.CharField(label="Matrícula", max_length=20,
        widget=forms.TextInput( attrs={
            'class': 'login-input',
        })
    )

    senha = forms.CharField(label="Senha",
        widget=forms.PasswordInput(attrs={
            'class': 'login-input',
        })
    )