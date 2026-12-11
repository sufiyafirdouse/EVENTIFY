from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'event_code',
        'category',
        'date',
        'venue',
        'available_seats',
    )
    list_filter = ('category', 'date')
    search_fields = ('name', 'event_code', 'venue')
