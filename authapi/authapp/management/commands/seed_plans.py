from django.core.management.base import BaseCommand
from apps.subscriptions.models import Plans, DurationChoices


PLANS = [
    {
        "name": "Basic",
        "description": "Apply to up to 20 jobs per day with Easy Apply automation.",
        "price": 9.99,
        "duration": DurationChoices.MONTHLY,
    },
    {
        "name": "Standard",
        "description": "Apply to up to 50 jobs per day with Easy Apply + external job automation.",
        "price": 29.99,
        "duration": DurationChoices.MONTHLY,
    },
    {
        "name": "Premium",
        "description": "Unlimited job applications per day with full automation and priority support.",
        "price": 59.99,
        "duration": DurationChoices.MONTHLY,
    },
    {
        "name": "Basic Daily",
        "description": "Try the Basic plan for 1 day.",
        "price": 1.99,
        "duration": DurationChoices.DAILY,
    },
]


class Command(BaseCommand):
    help = "Seed the database with default subscription plans"

    def handle(self, *args, **options):
        created = 0
        for data in PLANS:
            _, is_new = Plans.objects.get_or_create(
                name=data["name"],
                duration=data["duration"],
                defaults={
                    "description": data["description"],
                    "price": data["price"],
                },
            )
            if is_new:
                created += 1
                self.stdout.write(self.style.SUCCESS(f"  Created: {data['name']} (${data['price']})"))
            else:
                self.stdout.write(f"  Exists:  {data['name']} — skipped")

        self.stdout.write(self.style.SUCCESS(f"\nDone. {created} plan(s) created."))
