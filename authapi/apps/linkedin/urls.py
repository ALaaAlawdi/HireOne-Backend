from django.urls import path
from .views import (
    UserLinkedInAccountView,
    ScraperViewToGetLinkedInAccountCredentials,
    ScraperViewToGetUserResume,
    smooth_apply_view,
)

urlpatterns = [
    path("accounts/", UserLinkedInAccountView.as_view(), name="user-linkedin-credentials"),
    path("accounts/get/", ScraperViewToGetLinkedInAccountCredentials.as_view(), name="scraper-view-to-get-linkedin-credentials"),
    path("resume/get/", ScraperViewToGetUserResume.as_view(), name="scraper-view-to-get-user-resume"),
    path("smooth/apply/", smooth_apply_view, name="smooth-apply"),
]
