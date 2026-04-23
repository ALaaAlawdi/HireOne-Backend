"""
Build a linkedin_scraper Person object from the user's Django DB profile.

This is the inverse of PersonScraper.scrape(): instead of reading data from
a live LinkedIn page, it constructs the same Person model from our stored
UserDetails / UserExperience / UserEducation / UserCertifications /
UserProjects / UserPreferences rows.
"""

from datetime import date
from typing import Optional

from django.contrib.auth.models import User

from apps.core.helpers import safe_b64decode
from apps.core.logger import setup_logger
from apps.profiles.models import (
    UserCertifications,
    UserDetails,
    UserEducation,
    UserExperience,
    UserPreferences,
    UserProjects,
)
from linkedin.linkedin_scraper.models.person import (
    Accomplishment,
    Contact,
    Education,
    Experience,
    Person,
)

logger = setup_logger(__name__)


def _fmt_date(d) -> Optional[str]:
    """Format a date/datetime to 'Mon YYYY', or return None."""
    if not d:
        return None
    return d.strftime("%b %Y") if isinstance(d, date) else str(d)


def _decode(value: str) -> Optional[str]:
    """Base64-decode a field and return None if empty."""
    if not value:
        return None
    result = safe_b64decode(value)
    return result.strip() or None


def build_person_from_db(user: User, linkedin_url: Optional[str] = None) -> Person:
    """
    Construct a Person object populated from the user's database profile.

    Args:
        user:         Django User instance.
        linkedin_url: The user's LinkedIn profile URL.
                      Required by the Person validator (must contain /in/).
                      Falls back to linkedin.com/in/<username>/ if omitted.

    Returns:
        Person — fully populated from DB data.
    """
    details = UserDetails.objects.filter(user=user).first()
    prefs = UserPreferences.objects.filter(user=user).first()
    experiences = list(UserExperience.objects.filter(user=user).order_by("-start_date"))
    educations = list(UserEducation.objects.filter(user=user).order_by("-start_date"))
    certifications = list(UserCertifications.objects.filter(user=user))
    projects = list(UserProjects.objects.filter(user=user).order_by("-start_date"))

    # ── Name & location ───────────────────────────────────────────────────────
    first = _decode(details.first_name) if details else None
    last = _decode(details.last_name) if details else None
    name = " ".join(filter(None, [first, last])) or None
    location = _decode(details.location) if details else None

    # ── About (summary from preferences) ─────────────────────────────────────
    about = prefs.summary if prefs else None

    # ── Contacts ──────────────────────────────────────────────────────────────
    contacts: list[Contact] = []
    if user.email:
        contacts.append(Contact(type="email", value=user.email))
    if details and details.mobile_number:
        phone = _decode(details.mobile_number)
        if phone:
            contacts.append(Contact(type="phone", value=phone))

    # ── Experiences ───────────────────────────────────────────────────────────
    exp_list: list[Experience] = [
        Experience(
            position_title=e.title or None,
            institution_name=e.company or None,
            from_date=_fmt_date(e.start_date),
            to_date=_fmt_date(e.end_date) or "Present",
            description=e.description or None,
        )
        for e in experiences
    ]

    # ── Educations ────────────────────────────────────────────────────────────
    edu_list: list[Education] = [
        Education(
            institution_name=e.institute or None,
            degree=e.major or None,
            from_date=_fmt_date(e.start_date),
            to_date=_fmt_date(e.end_date),
        )
        for e in educations
    ]

    # ── Accomplishments (certifications + projects) ───────────────────────────
    accomplishments: list[Accomplishment] = []
    for cert in certifications:
        if cert.ceritification_name:
            accomplishments.append(
                Accomplishment(
                    category="certification",
                    title=cert.ceritification_name,
                    credential_url=cert.certification_link or None,
                    description=cert.description or None,
                )
            )
    for proj in projects:
        if proj.name:
            accomplishments.append(
                Accomplishment(
                    category="project",
                    title=proj.name,
                    credential_url=proj.link or None,
                    description=proj.description or None,
                )
            )

    # ── LinkedIn URL ──────────────────────────────────────────────────────────
    if not linkedin_url:
        linkedin_url = f"https://www.linkedin.com/in/{user.username}/"
        logger.warning(
            f"linkedin_url not provided — using fallback: {linkedin_url}",
            extra={"user_id": user.pk},
        )

    logger.info(
        f"Built Person from DB: name={name!r}, "
        f"experiences={len(exp_list)}, educations={len(edu_list)}, "
        f"accomplishments={len(accomplishments)}, contacts={len(contacts)}",
        extra={"user_id": user.pk},
    )

    return Person(
        linkedin_url=linkedin_url,
        name=name,
        location=location,
        about=about,
        open_to_work=True,
        experiences=exp_list,
        educations=edu_list,
        accomplishments=accomplishments,
        contacts=contacts,
    )
