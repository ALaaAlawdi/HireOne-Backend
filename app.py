from django.core.management.base import BaseCommand
import threading

class Command(BaseCommand):
    help = 'List running Python threads'

    def handle(self, *args, **kwargs):
        for thread in threading.enumerate():
            self.stdout.write(f"Thread name: {thread.name}, alive: {thread.is_alive()}")
