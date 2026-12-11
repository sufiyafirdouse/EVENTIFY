import django_filters

from .models import Event


class EventFilter(django_filters.FilterSet):
    start_date = django_filters.DateFilter(field_name='date', lookup_expr='gte')
    end_date = django_filters.DateFilter(field_name='date', lookup_expr='lte')
    min_price = django_filters.NumberFilter(field_name='ticket_price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='ticket_price', lookup_expr='lte')

    class Meta:
        model = Event
        fields = ('category',)
