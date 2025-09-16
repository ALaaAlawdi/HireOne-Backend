
from ..models import UserDetails, UserPreferences , UserExperience , UserProjects , UserEducation , UserCertifications
from ..helpers import safe_b64encode ,format_to_yyyy_mm_dd
import json
from ..logger import setup_logger
from typing import Tuple, Any, Dict

logger = setup_logger(__name__)

def get_user_details(user_id: int):
    try:
            return (
            UserDetails.objects.filter(user_id=user_id).first(),
            UserPreferences.objects.filter(user_id=user_id).first(),
            UserExperience.objects.filter(user_id=user_id),
            UserProjects.objects.filter(user_id=user_id),
            UserEducation.objects.filter(user_id=user_id),
            UserCertifications.objects.filter(user_id=user_id)
            )
    except Exception as e:
            return f"Error fetching user data: {str(e)}"
    
def get_or_update_userDetails(user:int , extracted_info: Dict[str, Any] ) -> None:
        try:
            UserDetails.objects.update_or_create(
                user_id=user,
                defaults={
                    "first_name": safe_b64encode(extracted_info.get("first_name", "")),
                    "last_name": safe_b64encode(extracted_info.get("last_name", "")),
                    "position": safe_b64encode(extracted_info.get("Job_title", "")),
                    "location": safe_b64encode("Riyadh, Saudi Arabia"),
                    "mobile_number": safe_b64encode(
                        extracted_info.get("telephone", "")
                    ),
                    "user_skills": safe_b64encode(
                        json.dumps(extracted_info.get("Skills", []))
                    ),
                    "country_code": safe_b64encode("+966"),
                    "nationality": safe_b64encode("Saudi") ,
                    "english_proficiency":  safe_b64encode("Professional") ,
                    "arabic_proficiency": safe_b64encode("Native"),
                },
            )
        except Exception as e:
            logger.exception("Failed to save UserDetails", extra={"user_id": user})

def update_or_create_userExperience(user : int , extracted_info : Dict[str, Any]) -> None:
        for exp in extracted_info.get("Experience", []):
                try:
                        UserExperience.objects.update_or_create(
                        user_id=user,
                        title=exp.get("title", ""),
                        company=exp.get("company", ""),
                        description=exp.get("description", ""),
                        start_date=format_to_yyyy_mm_dd(exp.get("start_date", None)),
                        end_date=format_to_yyyy_mm_dd(exp.get("end_date", None)),
                        )
                except Exception:
                        logger.exception(
                                "Failed to upsert UserExperience",
                                extra={"user_id": user, "title": exp.get("title"), "company": exp.get("company")}
                        )

def update_or_create_userProjects(user: int , extracted_info: Dict[str,Any]) -> None:
        try:
           for proj in extracted_info.get("Projects", []):
                        # convert start_date and end_date to YYYY-MM-DD format
                        UserProjects.objects.update_or_create(
                                user_id=user,
                                name=proj.get("name", ""),
                                description=proj.get("description", ""),
                                link=proj.get("link", ""),
                                start_date=format_to_yyyy_mm_dd(proj.get("start_date", "")),
                                end_date=format_to_yyyy_mm_dd(proj.get("end_date", "")),
                        )
        except Exception as e:
            logger.exception("Failed to upsert UserProjects", extra={"user_id": user, "name": proj.get("name")})

def update_or_create_userEducation(user: int , extracted_info: Dict[str,Any]) -> None:
        # Save Education
        try:
           for edu in extracted_info.get("Education", []):
                UserEducation.objects.update_or_create(
                        user_id=user,
                        institute=edu.get("instituteName", ""),
                        major=edu.get("description", ""),
                        start_date=format_to_yyyy_mm_dd(edu.get("startDate", "")),
                        end_date=format_to_yyyy_mm_dd(edu.get("endDate", "")),
                        grade=edu.get("grade", ""),
                )
        except Exception as e:
                logger.exception("Failed to upsert UserEducation", extra={"user_id": user, "institute": edu.get("instituteName")})

def update_or_create_userCertifications(user: int, extracted_info:  Dict[str, Any]) -> None:
        try:
            for cert in extracted_info.get("Certifications", []):
                UserCertifications.objects.update_or_create(
                                user_id=user,
                                ceritification_name=cert.get("name", ""),
                                certification_link=cert.get("url", ""),
                                description=cert.get("description", ""),
                        )
        except Exception as e:
                logger.exception("Failed to upsert UserCertifications", extra={"user_id": user, "name": cert.get("name")})

def update_or_create_user_preferences(user: int, preferences: Dict[str, Any]) -> None:
    """
    Upsert user preferences.
    """
    try:
        UserPreferences.objects.update_or_create(
            user_id=user,
            defaults={
                "job_locations": [
                    "Riyadh, Saudi Arabia",
                    "Jeddah, Saudi Arabia",
                    "Dammam, Saudi Arabia",
                    "Khobar, Saudi Arabia",
                    "Dhahran, Saudi Arabia",
                    "Makkah, Saudi Arabia",
                    "Madinah, Saudi Arabia",
                ],
                "job_titles": preferences.get("job_titles", []),
                "current_salary": preferences.get("current_salary", 0),
                "expected_salary": preferences.get("expected_salary", 0),
                "notice_period": preferences.get("notice_period", ""),
                "headline": preferences.get("headline", ""),
                "cover_letter": preferences.get("cover_letter", ""),
                "summary": preferences.get("summary", ""),
                "ai_prediction": preferences.get("ai_prediction", True),
                "total_experience": preferences.get("total_experience", ""),
            },
        )
    except Exception:
        logger.exception("Failed to upsert UserPreferences", extra={"user_id": user})


