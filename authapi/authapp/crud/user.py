# Moved to apps/profiles/queries.py — kept here for backward-compatible imports.
from apps.profiles.queries import (
    get_user_details,
    get_or_update_userDetails,
    update_or_create_userExperience,
    update_or_create_userProjects,
    update_or_create_userEducation,
    update_or_create_userCertifications,
    update_or_create_user_preferences,
)

__all__ = [
    "get_user_details",
    "get_or_update_userDetails",
    "update_or_create_userExperience",
    "update_or_create_userProjects",
    "update_or_create_userEducation",
    "update_or_create_userCertifications",
    "update_or_create_user_preferences",
]
