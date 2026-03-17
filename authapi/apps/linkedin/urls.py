from django.urls import path
from .views import (
    UserLinkedInAccountView,
    ScraperViewToGetLinkedInAccountCredentials,
    ScraperViewToGetUserResume,
)

urlpatterns = [
    path("accounts/", UserLinkedInAccountView.as_view(), name="user-linkedin-credentials"),
    path("accounts/get/", ScraperViewToGetLinkedInAccountCredentials.as_view(), name="scraper-view-to-get-linkedin-credentials"),
    path("resume/get/", ScraperViewToGetUserResume.as_view(), name="scraper-view-to-get-user-resume"),
]
