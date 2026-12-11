from django.db import models


class Event(models.Model):
    class Category(models.TextChoices):
        CONCERT = 'Concert', 'Concert'
        CONFERENCE = 'Conference', 'Conference'
        SPORTS = 'Sports', 'Sports'
        THEATRE = 'Theatre', 'Theatre'
        WORKSHOP = 'Workshop', 'Workshop'
        TECHNOLOGY = 'Technology', 'Technology'
        ENTERTAINMENT = 'Entertainment', 'Entertainment'

    event_code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=200)
    description = models.TextField()
    venue = models.CharField(max_length=255)
    category = models.CharField(max_length=32, choices=Category.choices)
    date = models.DateField(db_index=True)
    time = models.TimeField()
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2)
    available_seats = models.PositiveIntegerField(default=0)
    image_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('date', 'time', 'id')

    def __str__(self):
        return f'{self.name} ({self.event_code})'
