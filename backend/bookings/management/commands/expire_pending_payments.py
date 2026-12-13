from django.core.management.base import BaseCommand

from bookings.services import expire_pending_payments


class Command(BaseCommand):
    help = 'Release ticket reservations for expired Razorpay checkouts.'

    def handle(self, *args, **options):
        expire_pending_payments()
        self.stdout.write(self.style.SUCCESS('Expired payment reservations released.'))
