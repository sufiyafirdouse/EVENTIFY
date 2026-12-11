from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import EventifyUserChangeForm, EventifyUserCreationForm
from .models import User


@admin.register(User)
class EventifyUserAdmin(UserAdmin):
    add_form = EventifyUserCreationForm
    form = EventifyUserChangeForm
    model = User
    ordering = ('email',)
    list_display = ('email', 'full_name', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    search_fields = ('email', 'full_name')

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('full_name', 'role')}),
        (
            'Permissions',
            {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')},
        ),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': ('email', 'full_name', 'role', 'password1', 'password2', 'is_staff', 'is_superuser'),
            },
        ),
    )
