from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('id', 'event', 'user', 'tickets', 'total_price', 'status', 'booked_at')
    list_filter = ('status', 'booked_at')
    search_fields = ('event__event_code', 'event__name', 'user__email')
    readonly_fields = ('user', 'event', 'tickets', 'unit_price', 'total_price', 'booked_at')
