from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import User


class EventifyUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ('email', 'full_name', 'role')


class EventifyUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = '__all__'
