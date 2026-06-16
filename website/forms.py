from django import forms
from .models import WebsiteEnquiry


class WebsiteEnquiryForm(forms.ModelForm):
    class Meta:
        model = WebsiteEnquiry
        fields = [
            "full_name",
            "email",
            "phone",
            "subject",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Full Name",
                "required": True,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Email",
                "required": True,
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "Phone",
            }),
            "subject": forms.TextInput(attrs={
                "placeholder": "Subject",
                "required": True,
            }),
            "message": forms.Textarea(attrs={
                "placeholder": "Message",
                "required": True,
                "rows": 5,
            }),
        }