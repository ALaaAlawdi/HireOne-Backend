from rest_framework.response import Response
from rest_framework import status as http_status
import os
import re
import base64
import io

# load env
from dotenv import load_dotenv

load_dotenv()
import pdfplumber
import openai
import re
from .models import (
    User,
    UserDetails,
    UserExperience,
    UserProjects,
    UserEducation,
    UserCertifications,
    UserPreferences,
    UserFiles,
    JobStatus
)
from django.conf import settings
from django.utils import timezone
from django.template.loader import render_to_string
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from datetime import timedelta
from .models import UserReports, UserJobs
from datetime import datetime
import requests
import time
from typing import Any
import os
import uuid
import json
from .models import User, UserJobs
from .logger import setup_logger

logger = setup_logger(__name__)

def build_response(
    message="No message found",
    status=False,
    status_code=500,
    response=None,
    http_status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
):
    return Response(
        {
            "message": message,
            "status": status,
            "status_code": status_code,
            "response": response,
        },
        status=http_status_code,
    )


def safe_b64encode(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


import base64
import binascii


def safe_b64decode(encoded: str) -> str:
    try:
        print(encoded)
        ascii_encoded = encoded.encode("ascii")
        print(ascii_encoded)
        return base64.b64decode(ascii_encoded).decode("utf-8")
    except (binascii.Error, UnicodeEncodeError, UnicodeDecodeError, ValueError):
        return encoded


def build_prompt_resume_extraction(resume_text: str) -> str:
    return f"""
    You are an expert extraction algorithm tasked with extracting relevant information from a provided resume and generating professional content based on that data. Follow these instructions precisely to ensure accurate extraction and high-quality, concise output. All generated content must be professional, aligned with the extracted data, and avoid any fabrication of information not present in the resume.

    If no job title is present, generate an appropriate one based on experience and skills
    Extract all info Resume
    first_name : string name
    last_name : string last name
    email : string email 
    telephone : string telephone
    city : string city
    birthdate : string
    For linkedin_link and website_links, extract only the raw URLs (e.g., https://www.linkedin.com/in/johndoe ,https://johndoe.com). Do not include the words LinkedIn,website, or Kaggle in the extracted values.
    Job_title
    summary
    address 
    Gender
    Marital_status
    Job_title 
    the date alawys in It must be in YYYY-MM-DD format.example “2024-08” value has an invalid date format. It must be in YYYY-MM-DD format. it should be like this 2024-08-01
    Critical Extraction Requirements
    MANDATORY: Extract ALL instances of the following categories
    All Skills - Technical skills, soft skills, programming languages, tools, frameworks, methodologies
    All Experience - Every job, internship, volunteer work, freelance project mentioned
    All Education - Degrees, courses, bootcamps, online certifications, workshops
    All Projects - Personal projects, academic projects, work projects, open source contributions
    All Certifications - Professional certifications, licenses, badges, credentials
    All Languages - Programming languages

    <Resume_start>:
    {resume_text}
    </Resume_end>

    Important Guidelines
    Never fabricate information - only use data present in the resume
    Extract location as country name only
    Maintain professional tone in all generated content
    Ensure generated content aligns with extracted experience and skills
    Keep all generated content concise and impactful
    No Placeholder Text: Replace any placeholder text (e.g., [Your name]) with the extracted data or omit if not available.
    Dont Generate any fake urls.

    Quality Assurance Checklist
    Before finalizing extraction, verify:
    All skills mentioned in the resume are captured
    All work experiences are included with complete details
    All educational backgrounds are extracted
    All projects are documented with available details
    All certifications are listed without fake URLs
    All programming and spoken languages are included
    Generated content aligns with extracted data

    Output format (respond with a valid JSON object matching this schema):

    {{
      "first_name": "string",
      "last_name": "string",
      "email": "string",
      "telephone": "string",
      "city": "string",
      "birthdate": "string",
      "linkedin_link": "string",
      "website_link": "string",
      "summary": "string",
      "address": "string",
      "Gender": "string",
      "Marital_status": "string",
      "Job_title": "string",
      "Skills": [
        "string"
      ],
      "Experience": [
        {{
          "title": "string",
          "company": "string",
          "start_date": "string",
          "end_date": "string",
          "description": "string"
        }}
      ],
      "Projects": [
        {{
          "name": "string",
          "description": "string",
          "link": "string",
          "start_date": "string",
          "end_date": "string"
        }}
      ],
      "Education": [
        {{
          "instituteName": "string",
          "description": "string",
          "startDate": "string",
          "endDate": "string",
          "grade": "string"
        }}
      ],
      "Certifications": [
        {{
          "name": "string",
          "url": "string"
        }}
      ]
    }}
    if the experince has persent date then it should be in YYYY-MM-DD format.Persent Date {timezone.now().strftime('%Y-%m-%d')}
    Gender should be male or famale based on the person name
    Marital_status should be single or married based on the person name
    replace any placeholder text (e.g., [Your name]) with the extracted data or omit if not available.
    remove remove the ```json and ``` any alawys return a valid json
    """


def openai_chat(
    prompt: str, model: str = "gpt-4o", temperature: float = 0.7, max_tokens: int = 4096
) -> str:

    openai.api_key = os.getenv("OPENAI_API_KEY")

    response = openai.ChatCompletion.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )

    return response["choices"][0]["message"]["content"].strip()


def convert_to_markdown(text):

    # Convert headings (assuming uppercase is a heading)
    text = re.sub(r"^([A-Z][A-Z ]+)$", r"## \1", text, flags=re.MULTILINE)

    # Convert bullet points or numbered lists
    text = re.sub(r"^\s*[-•*]\s+", r"- ", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", r"1. ", text, flags=re.MULTILINE)

    # Add bold (any capitalized words will be turned into bold, refine as needed)
    text = re.sub(r"\b([A-Z][A-Z]+)\b", r"**\1**", text)
    logger.debug("Convert Text to Markdown")
    return text


def read_pdf(file_path: str) -> str:
    text = ""

    logger.info(f"Read File { file_path } ")

    with open(file_path, "rb") as f:
        encoded_data = f.read()
    try:
        # Use BytesIO to simulate a file in memory
        with pdfplumber.open(io.BytesIO(encoded_data)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        logger.info("Info: Read File ")
    except Exception as e:
        logger.error(f"Failed to read PDF : {str(e)}")
        raise ValueError(f"Failed to read PDF : {str(e)}")
        
    text = convert_to_markdown(text)
    return text.strip()


# Convert date string to YYYY-MM-DD format
def format_to_yyyy_mm_dd(date_str):
    if not date_str:
        return None

    date_str = date_str.strip()

    input_formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%b %Y",
        "%B %Y",
        "%Y",
    ]

    for fmt in input_formats:
        try:
            parsed_date = datetime.strptime(date_str, fmt)
            return parsed_date.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


# Function to save extracted resume information into the database
def save_extracted_resume_info(user, extracted_info):
    logger.info("Saving extracted resume info ", extra={"user_id": user })
    try:

        # Save UserDetails (update or create)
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

        # Save Experiences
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


        # Save Projects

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

        # Save Education
        for edu in extracted_info.get("Education", []):
            UserEducation.objects.update_or_create(
                user_id=user,
                institute=edu.get("instituteName", ""),
                major=edu.get("description", ""),
                start_date=format_to_yyyy_mm_dd(edu.get("startDate", "")),
                end_date=format_to_yyyy_mm_dd(edu.get("endDate", "")),
                grade=edu.get("grade", ""),
            )

        # Save Certifications
        for cert in extracted_info.get("Certifications", []):
            UserCertifications.objects.update_or_create(
                user_id=user,
                ceritification_name=cert.get("name", ""),
                certification_link=cert.get("url", ""),
                description=cert.get("description", ""),
            )

        return True, "Resume information saved successfully."

    except User.DoesNotExist:
        logger.error("User not found", extra={"user_id": user})
        return False, "User not found."
    except Exception as e:
        logger.exception("Unexpected error while saving resume information", extra={"user_id": user})
        return False, f"An error occurred: {str(e)}"


def build_prompt_user_preferences(
    user_details, skills, experience, projects, certifications
):
    return f"""
    You are an AI assistant tasked with generating job preferences for a user based on their profile.
    Here is the user's information:

    User Details:
    {safe_b64decode(user_details.first_name if user_details.first_name else "")}
    {safe_b64decode(user_details.last_name if user_details.last_name else "")}
    {safe_b64decode(user_details.position if user_details.position else "")}
    {safe_b64decode(user_details.country_code if user_details.country_code else "")}
    {safe_b64decode(user_details.mobile_number if user_details.mobile_number else "")}
    {safe_b64decode(user_details.location if user_details.location else "")}
    {safe_b64decode(user_details.nationality if user_details.nationality else "")}
    {safe_b64decode(user_details.english_proficiency if user_details.english_proficiency else "")}
    {safe_b64decode(user_details.arabic_proficiency if user_details.arabic_proficiency else "")}
    {json.loads(base64.b64decode(skills).decode())}

    Skills:
    {skills}

    Experience:
    {experience}

    Projects:
    {projects}

    Certifications:
    {certifications}

    Generate Summary
    A LinkedIn summary, also known as the "About" section, has a maximum character limit of 2,600 characters, which is roughly equivalent to 370-400 words However, it's not necessary to use all the available space; a well-crafted summary can be effective within a shorter length, often between 250 to 500 words. The key is to be concise and engaging, highlighting your professional experience, skills, and achievements in a way that captures the reader's attention.

    Generate Cover_Letter
    Generate A cover letter to use it for LinkedIn should generally be between half a page and a full page in length, with a word count of 250-400 words, and consist of 3-6 paragraphs.This length ensures it's concise enough to hold the reader's attention while still providing enough detail about your qualifications and experience.
    Dear Hiring Manager,
    [Professional introduction and interest paragraph]
    [Qualifications and experience paragraph(s)]
    [Closing and call to action paragraph]
    Sincerely,
    [First Name] [Last Name]

    Generate Headline 
    Generate A CV headline, also known as a CV title or header, is a concise one-line summary of your professional profile that appears at the top of your CV, immediately below your name. It's designed to quickly capture a recruiter's attention and highlight your most relevant skills and experience for a specific job.

    Generate job titles
    And You are an AI agent expert in writing job titles to search from linkedin or other platforms
    You need to make sure that the job titles are related to users skills and summary 
    If a user is an AI developer you should go with the AI based jobs according to his experience
    If he is a Buisness Analyst you will write job titles for a Buisness Analyst
    Now You have this all information to write the keywords for searching.
    Users Skills
    Now the total experience is to be calaculated by adding the total jobs user has accomplished
    User Experience
    You also have to keep the user projects in mind and write job titles to search accordingly
    Here are some of users projects Generate only five job tiltes 

    Based on this information, generate a JSON object with the following fields:
    - job_locations: only Saudi Arabia add.
    - job_titles: list of preferred job titles
    - current_salary: number (estimate if not provided)
    - expected_salary: number (estimate if not provided)
    - notice_period: string
    - headline: string (short professional headline)
    - cover_letter: string (short cover letter)
    - summary: string (professional summary)
    - ai_prediction: boolean (true if AI predicts a good fit for tech jobs)
    - total_experience: string (e.g., "3 years")

    Respond ONLY with a valid JSON object matching this schema.
    """


def extract_valid_json(response_text: str) -> Any:

    if not isinstance(response_text, str):
        logger.warning("extract_valid_json called with non-string input", extra={"type": type(response_text)})
        return None  # Changed to return None for non-string inputs

    # Remove markdown code block markers
    if "```" in response_text:
        response_text = re.sub(
            r"```json|```", "", response_text, flags=re.IGNORECASE
        ).strip()
        logger.debug("Stripped markdown code fences", extra={"preview": response_text[:100]})

    # Try full parse first
    try:
        return json.loads(response_text)
        logger.info("Successfully parsed full JSON string")
    except json.JSONDecodeError:
        logger.debug("Full parse failed, trying fallback candidates", extra={"error": str(e)})
    
    # Find all potential JSON objects (non-greedy)
    json_candidates = re.findall(r"\{.*?\}", response_text, flags=re.DOTALL)
    logger.debug("Found JSON candidates", extra={"count": len(json_candidates)})
    for candidate in json_candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue  # Try next match
    
    logger.error("Failed to extract valid JSON from response")
    # If nothing worked, return None instead of raising
    return None

def save_jobs_from_response(user_id, response, is_easy_apply="true"):
    """
    Save jobs from the given response (list or dict) into the UserJobs table for the given user_id.
    """
    # Accept both list and dict
    if isinstance(response, list):
        results = response
    elif isinstance(response, dict):
        results = response.get("results", [])
    else:
        return False, "Invalid response format."

    
    jobs_saved = 0
    for result in results:
        jobs_data = result.get("jobs", {}).get("data", {}).get("jobs", [])
        for job in jobs_data:
            job_url = job.get("job_url", "")

            if not job_url:
                continue

            if UserJobs.objects.filter(user_id=user_id, job_url=job_url).exists():
                continue  # skip duplicates

            try:
                user_jobs = UserJobs.objects.create(
                    user_id=user_id,
                    job_title=job.get("job_title", ""),
                    company_name=job.get("company", ""),
                    company_url=job.get("company_url", ""),
                    location=job.get("location", ""),
                    job_url=job_url,
                    apply_url=job.get("apply_url", ""),
                    work_type=job.get("work_type") or "unknown",
                    posted_at=job.get("posted_at", ""),
                    salary=job.get("salary") or "",
                    description=job.get("description", ""),
                    is_easy_apply=job.get("is_easy_apply", is_easy_apply),
                    created_at=job.get("created_at", ""),
                    
                )

                
                if user_jobs.is_easy_apply is False:
                    user_jobs.status = "direct apply"
                else:
                    user_jobs.status = JobStatus.IN_PROGRESS
                user_jobs.save()
                jobs_saved += 1
            except Exception as e:
                print(f"Failed to save job {job_url}: {e}")

    return True, f"{jobs_saved} jobs saved for user {user_id}."

def generate_reference(user_id, uploaded_file):
    if not user_id or not uploaded_file:
        return None
    
    user_folder_name = f"user_{user_id}"
    folder_path = os.path.join(settings.MEDIA_ROOT, user_folder_name)
    os.makedirs(folder_path, exist_ok=True)

    file_name = f"cv_{uuid.uuid4()}.pdf"
    file_path = os.path.join(folder_path, file_name)

    # Write file to disk
    with open(file_path, "wb") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    cv_path = os.path.join(user_folder_name, file_name)

    return cv_path  # relative path for reference

def prepare_job_report_data(user_id, start_date):
    jobs = UserJobs.objects.filter(user_id=user_id, created_at__gte=start_date)
    total_jobs = jobs.count()

    easy_apply_jobs = jobs.filter(is_easy_apply=True)
    easy_apply_counts = easy_apply_jobs.count()

    direct_apply = jobs.filter(is_easy_apply=False)
    applied_easy = easy_apply_jobs.filter(status=JobStatus.APPLIED).count()
    in_progress_easy = easy_apply_jobs.filter(status=JobStatus.IN_PROGRESS).count()
    failed_easy = easy_apply_jobs.filter(status=JobStatus.ERROR).count()

    direct_jobs = jobs.filter(is_easy_apply=False)

    # Get easy_apply_jobs as list if full report is required later
    return {
        "total_jobs": total_jobs,
        "successful_easy": applied_easy,
        "easy_apply_total": easy_apply_counts,
        "direct_apply": direct_apply,
        "in_progress_easy": in_progress_easy,
        "failed_easy": failed_easy,
        "easy_apply_jobs": list(easy_apply_jobs),      # full list
        "direct_jobs": list(direct_jobs),# full list
    }


def generate_report_html(frequency, start_date, now, report_data, report_type):
    total_jobs = report_data["total_jobs"]
    applied_easy = report_data["easy_apply_total"]
    direct_jobs = len(report_data["direct_jobs"])
    successful = report_data.get("successful_easy", 0)
    in_progress = report_data.get("in_progress_easy", 0)
    failed = report_data.get("failed_easy", 0)
    non_easy_apply_jobs = report_data["direct_jobs"]

    def render_metric_card(label, value, color="#77E58F", icon="📊"):
        return f"""
            <div class="metric-card">
                <div class="metric-icon">{icon}</div>
                <div class="metric-label">{label}</div>
                <div class="metric-value" style="color: {color};">{value}</div>
            </div>
        """
    
    def render_easy_apply_breakdown():
        return f"""
        <div class="section-container">
            <h3 class="section-title">
                <span class="title-icon">📈</span>
                <span>Easy Apply Status Breakdown</span>
            </h3>
            <div class="status-cards-container">
                <!-- Successful -->
                <div class="status-card status-success">
                    <div class="status-icon">✅</div>
                    <div class="status-label">SUCCESSFUL</div>
                    <div class="status-value">{successful}</div>
                </div>

                <!-- In Progress -->
                <div class="status-card status-progress">
                    <div class="status-icon">⏳</div>
                    <div class="status-label">IN PROGRESS</div>
                    <div class="status-value">{in_progress}</div>
                </div>

                <!-- Failed -->
                <div class="status-card status-failed">
                    <div class="status-icon">❌</div>
                    <div class="status-label">FAILED</div>
                    <div class="status-value">{failed}</div>
                </div>
            </div>
        </div>
        """

    def render_direct_apply_section():
        import random
        import os
        
        if not non_easy_apply_jobs:
            return f"""
            <div class="section-container">
                <h3 class="section-title">
                    <span class="title-icon">🎯</span>
                    <span>External Apply Jobs</span>
                </h3>
                <div class="empty-state">
                    No external apply jobs found for this period.
                </div>
            </div>
            """
        
        # For short reports, only show the count
        if report_type != "full":
            return f"""
            <div class="section-container">
                <h3 class="section-title">
                    <span class="title-icon">🎯</span>
                    <span>External Apply Jobs</span>
                </h3>
                <div class="external-summary-card">
                    <div class="summary-icon">📋</div>
                    <div class="summary-count">{len(non_easy_apply_jobs)} External Apply Jobs</div>
                    <div class="summary-desc">Jobs requiring manual application process</div>
                    <a href="{os.getenv('VIEW_JOBS_URL', '#')}" class="btn-primary">
                        View All External Apply Jobs →
                    </a>
                </div>
            </div>
            """
        
        # For full reports, show job details
        max_jobs_to_show = 5
        jobs_to_show = random.sample(non_easy_apply_jobs, min(len(non_easy_apply_jobs), max_jobs_to_show))
        jobs_html = ""
        
        for i, job in enumerate(jobs_to_show, 1):
            jobs_html += f"""
            <div class="job-card">
                <div class="job-number">{i}</div>
                <div class="job-content">
                    <div class="job-title">{job.job_title}</div>
                    <div class="job-company">📍 {job.company_name}</div>
                    <a href="{job.job_url}" class="job-link" target="_blank">
                        View Job →
                    </a>
                </div>
            </div>
            """
            
        show_more = ""
        remaining = len(non_easy_apply_jobs) - len(jobs_to_show)
        if remaining > 0:
            show_more = f"""
            <div class="show-more-container">
                <a href="{os.getenv('VIEW_JOBS_URL', '#')}" class="btn-primary">
                    View {remaining} More Jobs →
                </a>
            </div>
            """

        # Add note about random selection for full reports
        selection_note = f"""
        <div class="info-note">
            <strong>📝 Note:</strong> Showing {len(jobs_to_show)} randomly selected jobs from {len(non_easy_apply_jobs)} total External apply positions.
        </div>
        """ if len(non_easy_apply_jobs) > max_jobs_to_show else ""
            
        return f"""
        <div class="section-container">
            <h3 class="section-title">
                <span class="title-icon">🎯</span>
                <span>External Apply Jobs ({len(non_easy_apply_jobs)} total)</span>
            </h3>
            <div class="jobs-list-container">
                {selection_note}
                <div class="jobs-list">
                    {jobs_html}
                </div>
                {show_more}
            </div>
        </div>
        """

    # Generate LinkedIn icon as inline SVG for better compatibility
    linkedin_icon = '''<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="#0077B5">
        <path d="M19 0h-14c-2.761 0-5 2.239-5 5v14c0 2.761 2.239 5 5 5h14c2.762 0 5-2.239 5-5v-14c0-2.761-2.238-5-5-5zm-11 19h-3v-11h3v11zm-1.5-12.268c-.966 0-1.75-.79-1.75-1.764s.784-1.764 1.75-1.764 1.75.79 1.75 1.764-.783 1.764-1.75 1.764zm13.5 12.268h-3v-5.604c0-3.368-4-3.113-4 0v5.604h-3v-11h3v1.765c1.396-2.586 7-2.777 7 2.476v6.759z"/>
    </svg>'''

    return f"""
    <!DOCTYPE html>
    <html lang="en">    
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Job Application Report - {frequency.capitalize()}</title>
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}
            
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                line-height: 1.6;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }}
            
            .main-container {{
                max-width: 1000px;
                margin: 0 auto;
                background: #ffffff;
                border-radius: 16px;
                overflow: hidden;
                box-shadow: 0 20px 40px rgba(0,0,0,0.15);
            }}
            
            /* Header Styles */
            .header {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px 30px;
                text-align: center;
                position: relative;
            }}
            
            .header-overlay {{
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(255,255,255,0.05);
                backdrop-filter: blur(10px);
            }}
            
            .header-content {{
                position: relative;
                z-index: 1;
            }}
            
            .header-title {{
                font-size: 32px;
                font-weight: 700;
                margin-bottom: 8px;
            }}
            
            .header-subtitle {{
                font-size: 18px;
                font-weight: 500;
                opacity: 0.95;
                margin-bottom: 12px;
            }}
            
            .header-date {{
                background: rgba(255,255,255,0.2);
                display: inline-block;
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 14px;
            }}
            
            /* Content Container */
            .content {{
                padding: 30px;
            }}
            
            /* Section Styles */
            .section-container {{
                margin-bottom: 35px;
            }}
            
            .section-title {{
                font-size: 22px;
                color: #333;
                margin-bottom: 24px;
                text-align: center;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 10px;
            }}
            
            .title-icon {{
                font-size: 24px;
            }}
            
            /* Metric Cards */
            .metrics-container {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                max-width: 850px;
                margin: 0 auto;
            }}
            
            .metric-card {{
                padding: 24px;
                border-radius: 12px;
                background: linear-gradient(135deg, #ffffff 0%, #f8fafd 100%);
                box-shadow: 0 4px 12px rgba(0,0,0,0.08);
                text-align: center;
                border: 1px solid #e8eef7;
                transition: transform 0.3s ease, box-shadow 0.3s ease;
            }}
            
            .metric-card:hover {{
                transform: translateY(-2px);
                box-shadow: 0 6px 20px rgba(0,0,0,0.12);
            }}
            
            .metric-icon {{
                font-size: 24px;
                margin-bottom: 12px;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 30px;
            }}
            
            .metric-label {{
                font-size: 14px;
                color: #666;
                margin-bottom: 8px;
                font-weight: 500;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            
            .metric-value {{
                font-size: 32px;
                font-weight: bold;
            }}
            
            /* Status Cards */
            .status-cards-container {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                max-width: 700px;
                margin: 0 auto;
            }}
            
            .status-card {{
                border-radius: 12px;
                padding: 24px;
                text-align: center;
                border-width: 2px;
                border-style: solid;
                transition: transform 0.3s ease;
            }}
            
            .status-card:hover {{
                transform: scale(1.02);
            }}
            
            .status-success {{
                background: #e8f5e8;
                border-color: #4caf50;
            }}
            
            .status-progress {{
                background: #fff3e0;
                border-color: #f39c12;
            }}
            
            .status-failed {{
                background: #ffebee;
                border-color: #e74c3c;
            }}
            
            .status-icon {{
                font-size: 32px;
                margin-bottom: 12px;
            }}
            
            .status-label {{
                font-size: 14px;
                font-weight: 700;
                margin-bottom: 8px;
                letter-spacing: 0.5px;
            }}
            
            .status-success .status-label {{
                color: #2e7d32;
            }}
            
            .status-progress .status-label {{
                color: #ef6c00;
            }}
            
            .status-failed .status-label {{
                color: #c62828;
            }}
            
            .status-value {{
                font-size: 28px;
                font-weight: 800;
            }}
            
            .status-success .status-value {{
                color: #2e7d32;
            }}
            
            .status-progress .status-value {{
                color: #ef6c00;
            }}
            
            .status-failed .status-value {{
                color: #c62828;
            }}
            
            /* External Summary Card */
            .external-summary-card {{
                background: #fff3e0;
                border: 2px solid #ff9800;
                border-radius: 10px;
                padding: 20px;
                text-align: center;
                max-width: 450px;
                margin: 0 auto;
            }}
            
            .summary-icon {{
                font-size: 28px;
                margin-bottom: 10px;
            }}
            
            .summary-count {{
                font-size: 18px;
                font-weight: 600;
                color: #ef6c00;
                margin-bottom: 6px;
            }}
            
            .summary-desc {{
                font-size: 13px;
                color: #bf360c;
                margin-bottom: 16px;
            }}
            
            /* Job Cards */
            .jobs-list-container {{
                max-width: 600px;
                margin: 0 auto;
            }}
            
            .jobs-list {{
                margin-bottom: 16px;
            }}
            
            .job-card {{
                background: #fff;
                border: 1px solid #e0e6ed;
                border-radius: 8px;
                padding: 16px;
                margin-bottom: 12px;
                display: flex;
                gap: 15px;
                align-items: flex-start;
                transition: box-shadow 0.3s ease;
            }}
            
            .job-card:hover {{
                box-shadow: 0 3px 10px rgba(0,0,0,0.1);
            }}
            
            .job-number {{
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                width: 28px;
                height: 28px;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                font-weight: bold;
                font-size: 14px;
                flex-shrink: 0;
            }}
            
            .job-content {{
                flex: 1;
            }}
            
            .job-title {{
                font-size: 15px;
                font-weight: 600;
                color: #333;
                margin-bottom: 5px;
            }}
            
            .job-company {{
                font-size: 13px;
                color: #666;
                margin-bottom: 10px;
            }}
            
            .job-link {{
                display: inline-block;
                font-size: 12px;
                color: #0056b3;
                text-decoration: none;
                background: #e3f2fd;
                padding: 5px 10px;
                border-radius: 5px;
                transition: background 0.3s ease;
            }}
            
            .job-link:hover {{
                background: #bbdefb;
            }}
            
            /* Buttons */
            .btn-primary {{
                display: inline-block;
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                padding: 10px 20px;
                border-radius: 6px;
                text-decoration: none;
                font-weight: 500;
                font-size: 14px;
                transition: transform 0.3s ease, box-shadow 0.3s ease;
            }}
            
            .btn-primary:hover {{
                transform: translateY(-2px);
                box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
            }}
            
            .show-more-container {{
                text-align: center;
                margin-top: 16px;
            }}
            
            /* Info Note */
            .info-note {{
                background: #fff3cd;
                border: 1px solid #ffeaa7;
                border-radius: 6px;
                padding: 12px;
                margin-bottom: 16px;
                font-size: 13px;
                color: #856404;
            }}
            
            /* Empty State */
            .empty-state {{
                background: #f8f9fa;
                padding: 25px;
                border-radius: 8px;
                text-align: center;
                color: #666;
                max-width: 450px;
                margin: 0 auto;
                font-size: 14px;
            }}
            
            /* Footer */
            .footer {{
                background: #f8fafd;
                text-align: center;
                padding: 20px;
                border-top: 1px solid #e8eef7;
            }}
            
            .footer-brand {{
                font-size: 13px;
                color: #666;
                margin-bottom: 5px;
            }}
            
            .footer-brand strong {{
                color: #0056b3;
                font-weight: 600;
            }}
            
            .footer-date {{
                font-size: 11px;
                color: #999;
            }}
            
            /* Mobile Responsive Styles */
            @media (max-width: 768px) {{
                body {{
                    padding: 10px;
                }}
                
                .header {{
                    padding: 30px 20px;
                }}
                
                .header-title {{
                    font-size: 26px;
                }}
                
                .header-subtitle {{
                    font-size: 16px;
                }}
                
                .header-date {{
                    font-size: 13px;
                    padding: 6px 12px;
                }}
                
                .content {{
                    padding: 20px;
                }}
                
                .section-title {{
                    font-size: 18px;
                    flex-wrap: wrap;
                }}
                
                .metrics-container {{
                    grid-template-columns: 1fr;
                    gap: 15px;
                }}
                
                .metric-card {{
                    padding: 20px;
                }}
                
                .metric-value {{
                    font-size: 28px;
                }}
                
                .status-cards-container {{
                    grid-template-columns: 1fr;
                    gap: 15px;
                }}
                
                .status-card {{
                    padding: 20px;
                }}
                
                .job-card {{
                    padding: 16px;
                    flex-direction: column;
                    gap: 12px;
                }}
                
                .job-number {{
                    align-self: flex-start;
                }}
                
                .job-title {{
                    font-size: 15px;
                }}
                
                .btn-primary {{
                    padding: 10px 20px;
                    font-size: 14px;
                    display: block;
                    text-align: center;
                }}
                
                .footer {{
                    padding: 20px;
                }}
            }}
            
            @media (max-width: 480px) {{
                .header-title {{
                    font-size: 22px;
                }}
                
                .metric-label {{
                    font-size: 12px;
                }}
                
                .metric-value {{
                    font-size: 24px;
                }}
                
                .status-value {{
                    font-size: 24px;
                }}
                
                .section-title {{
                    font-size: 16px;
                }}
            }}
            
            /* Print Styles */
            @media print {{
                body {{
                    background: white;
                    padding: 0;
                }}
                
                .main-container {{
                    box-shadow: none;
                    border-radius: 0;
                }}
                
                .btn-primary {{
                    display: none;
                }}
            }}
        </style>
    </head>
    <body>
        <div class="main-container">
            <!-- Header Section -->
            <div class="header">
                <div class="header-overlay"></div>
                <div class="header-content">
                    <h1 class="header-title">📊 Job Application Report</h1>
                    <div class="header-subtitle">{frequency.capitalize()} Summary</div>
                    <div class="header-date">
                        📅 {start_date.strftime('%b %d, %Y')} → {now.strftime('%b %d, %Y')}
                    </div>
                </div>
            </div>

            <!-- Main Content -->
            <div class="content">
                <!-- Overview Metrics -->
                <div class="section-container">
                    <h2 class="section-title">
                        <span class="title-icon">📈</span>
                        <span>Application Overview</span>
                    </h2>
                    <div class="metrics-container">
                        {render_metric_card("Total Match Jobs", total_jobs, "#333", "📊")}
                        {render_metric_card("External Apply", direct_jobs, "#ff9800", "🎯")}
                        {render_metric_card("Easy Apply Jobs", applied_easy, "#4caf50", linkedin_icon)}
                    </div>
                </div>

                <!-- Easy Apply Breakdown -->
                {render_easy_apply_breakdown()}

                <!-- Direct Apply Jobs Section -->
                {render_direct_apply_section()}
            </div>

            <!-- Footer -->
            <div class="footer">
                <div class="footer-brand">
                    Generated by <strong>HireOne</strong>
                </div>
                <div class="footer-date">
                    Report generated on {now.strftime('%B %d, %Y at %I:%M %p')}
                </div>
            </div>
        </div>
    </body>
    </html>
    """

def generate_manual_preferences_email(user_first_name=None):
    greeting = f"Hi {user_first_name}," if user_first_name else "Hi there,"

    return f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Complete Your Preferences</title>
    </head>
    <body style="background-color: #f4f6f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; padding: 0; margin: 0;">
        <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; padding: 30px; border-radius: 10px; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.1);">
            <h2 style="color: #0056b3; margin-top: 0;">🚀 Complete Your Preferences</h2>
            <p style="font-size: 16px; color: #333;">{greeting}</p>
            <p style="font-size: 15px; color: #444;">
                We noticed that your preferences couldn’t be generated automatically. No worries! You can fill them out yourself using the secure form below.
            </p>
            <div style="text-align: center; margin: 30px 0;">
                <a href="http://127.0.0.1:8000/api/preferences/get-form/" 
                   style="display: inline-block; background-color: #0056b3; color: white; text-decoration: none; font-size: 16px; padding: 12px 24px; border-radius: 6px;">
                    Fill Out Preferences Form
                </a>
            </div>
            <p style="font-size: 14px; color: #777;">Thank you for helping us tailor the job search experience for you.</p>
            <p style="font-size: 14px; color: #555; margin-top: 40px;">– The HireOne Team</p>
        </div>
    </body>
    </html>
    """

def get_user_preferences_form_html():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8" />
      <title>User Preferences Form</title>
      <style>
        body {
          font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
          background-color: #f2f4f8;
          margin: 0;
          padding: 0;
        }
        .container {
          max-width: 750px;
          margin: 40px auto;
          background-color: #fff;
          border-radius: 10px;
          padding: 30px 40px;
          box-shadow: 0 10px 30px rgba(0, 0, 0, 0.07);
        }
        h2 {
          text-align: center;
          color: #0056b3;
          margin-bottom: 30px;
        }
        .form-row {
          display: flex;
          gap: 20px;
          margin-bottom: 10px;
        }
        .form-group {
          flex: 1;
          display: flex;
          flex-direction: column;
        }
        label {
          margin-bottom: 5px;
          font-weight: 600;
          color: #333;
        }
        input, select, textarea {
          padding: 10px;
          margin-bottom: 10px;
          border: 1px solid #ccc;
          border-radius: 6px;
          font-size: 14px;
        }
        textarea {
          resize: vertical;
          min-height: 80px;
        }
        .submit-btn {
          margin-top: 30px;
          display: block;
          width: 100%;
          padding: 12px;
          background-color: #0056b3;
          color: white;
          font-weight: bold;
          font-size: 16px;
          border: none;
          border-radius: 6px;
          cursor: pointer;
        }
        .submit-btn:hover {
          background-color: #00408f;
        }
      </style>
    </head>
    <body>
      <div class="container">
        <h2>📄 User Preferences Form</h2>
        <form id="preferences-form">
          <div class="form-group">
                <label>Email</label>
                <input type="email" name="email" required />
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>First Name</label>
              <input type="text" name="first_name" required />
            </div>
            <div class="form-group">
              <label>Last Name</label>
              <input type="text" name="last_name" required />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Location</label>
              <input type="text" name="location" required />
            </div>
            <div class="form-group">
              <label>Nationality</label>
              <input type="text" name="nationality" required />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label> Job Position</label>
              <input type="text" name="position" required />
            </div>
            <div class="form-group">
                <label>Location</label>
                <input type="text" name="location" required />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Country Code</label>
              <input type="text" name="country_code" required />
            </div>
            <div class="form-group">
              <label>Mobile Number</label>
              <input type="text" name="mobile_number" required />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>English Proficiency</label>
              <input type="text" name="english_proficiency" required />
            </div>
            <div class="form-group">
              <label>Arabic Proficiency</label>
              <input type="text" name="arabic_proficiency" />
            </div>
          </div>
          <div class="form-group">
            <label>User Skills (comma-separated)</label>
            <input type="text" name="user_skills" required />
          </div>
          <div class="form-group">
            <label>Headline</label>
            <input type="text" name="headline" required />
          </div>
          <div class="form-group">
            <label>Summary</label>
            <textarea name="summary" required></textarea>
          </div>
          <div class="form-group">
            <label>Cover Letter</label>
            <textarea name="cover_letter" required></textarea>
          </div>
          <div class="form-group">
            <label>Total Years of Experience</label>
            <input type="number" name="years_of_experience" required />
          </div>
          <button type="submit" id="submit-button" class="submit-btn">Save Preferences</button>
        </form>
      </div>
      <script>
        const submitBtn = document.getElementById("submit-button");

        submitBtn.addEventListener("click", function (event) {
            event.preventDefault();

            const formData = {
                email: encodeURIComponent(document.querySelector('[name="email"]').value),
                first_name: encodeURIComponent(document.querySelector('[name="first_name"]').value),
                last_name: encodeURIComponent(document.querySelector('[name="last_name"]').value),
                position: encodeURIComponent(document.querySelector('[name="position"]').value),
                location: encodeURIComponent(document.querySelector('[name="location"]').value),
                country_code: encodeURIComponent(document.querySelector('[name="country_code"]').value),
                mobile_number: encodeURIComponent(document.querySelector('[name="mobile_number"]').value),
                nationality: encodeURIComponent(document.querySelector('[name="nationality"]').value),
                english_proficiency: encodeURIComponent(document.querySelector('[name="english_proficiency"]').value),
                arabic_proficiency: encodeURIComponent(document.querySelector('[name="arabic_proficiency"]').value),
                user_skills: encodeURIComponent(document.querySelector('[name="user_skills"]').value),
                headline: encodeURIComponent(document.querySelector('[name="headline"]').value),
                summary: encodeURIComponent(document.querySelector('[name="summary"]').value),
                cover_letter: encodeURIComponent(document.querySelector('[name="cover_letter"]').value),
                years_of_experience: encodeURIComponent(document.querySelector('[name="years_of_experience"]').value),
            };

            fetch("http://127.0.0.1:8000/api/preferences/update/", {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(formData)
            })
            .then(response => {
                if (response.ok) {
                    alert("Preferences saved successfully!");
                } else {
                    alert("Failed to save preferences.");
                }
            })
            .catch(error => {
                console.error("Error:", error);
                alert("An error occurred.");
            });
        });
      </script>
    </body>
    </html>
    """

def get_jobs_tiltes(user_id):
    """
    accept user_id  and return a list of jobs tiltes and locations
    form the user referecen model
    the jobs tiles  as list job from user perferences model
    """
    try:
        user_preferences = UserPreferences.objects.get(user_id=user_id)
        job_titles = user_preferences.job_titles
        job_locations = user_preferences.job_locations
        has_jobs = bool(job_titles)
        has_locations = bool(job_locations)
        return job_titles, job_locations, has_jobs, has_locations
    except UserPreferences.DoesNotExist:
        return [], [], False, False

def get_user_cv_text(user_id,  prompt ):
    """
    Fetches and formats all user data from various tables into a readable template.
    """
    try:
        user_details = UserDetails.objects.filter(user_id=user_id).first()
        user_preferences = UserPreferences.objects.filter(user_id=user_id).first()
        experiences = UserExperience.objects.filter(user_id=user_id)
        projects = UserProjects.objects.filter(user_id=user_id)
        education = UserEducation.objects.filter(user_id=user_id)
        certifications = UserCertifications.objects.filter(user_id=user_id)
    except Exception as e:
        return f"Error fetching user data: {str(e)}"

    lines = []

    # User Details
    lines.append("User Details:")
    if user_details:
        lines.append(f"  First name: {safe_b64decode(user_details.first_name)}")
        lines.append(f"  Last name: {safe_b64decode(user_details.last_name)}")
        lines.append(f"  Position: {safe_b64decode(user_details.position)}")
        lines.append(f"  Location: {safe_b64decode(user_details.location)}")
        lines.append(f"  Country code: {safe_b64decode(user_details.country_code)}")
        lines.append(f"  Mobile number: {safe_b64decode(user_details.mobile_number)}")
        lines.append(f"  Location: {safe_b64decode(user_details.location)}")
        lines.append(f"  Nationality: {safe_b64decode(user_details.nationality)}")
        lines.append(
            f"  English proficiency: {safe_b64decode(user_details.english_proficiency)}"
        )
        lines.append(
            f"  Arabic proficiency: {safe_b64decode(user_details.arabic_proficiency)}"
        )
        try:
            decoded_skills = json.loads(
                base64.b64decode(user_details.user_skills).decode()
            )
        except Exception:
            decoded_skills = []

        lines.append(f"  User skills: {', '.join(decoded_skills)}")
    else:
        lines.append("  No user details found.")

    # User Preferences
    lines.append("\nUser Preferences:")
    if user_preferences:
        lines.append(
            f"  Job locations: {', '.join(user_preferences.job_locations) if user_preferences.job_locations else ''}"
        )
        lines.append(
            f"  Job titles: {', '.join(user_preferences.job_titles) if user_preferences.job_titles else ''}"
        )
        # lines.append(f"  Current salary: {user_preferences.current_salary}")
        # lines.append(f"  Expected salary: {user_preferences.expected_salary}")
        # lines.append(f"  Notice period: {user_preferences.notice_period}")
        lines.append(f"  Headline: {user_preferences.headline}")
        lines.append(f"  Cover letter: {user_preferences.cover_letter}")
        lines.append(f"  Summary: {user_preferences.summary}")
        lines.append(f"  AI prediction: {user_preferences.ai_prediction}")
        lines.append(f"  Total experience: {user_preferences.total_experience}")
    else:
        lines.append("  No user preferences found.")

    # Experience
    lines.append("\nExperience:")
    if experiences.exists():
        for exp in experiences:
            lines.append(
                f"  - Title: {exp.title}, Company: {exp.company}, Start: {exp.start_date}, End: {exp.end_date}, Description: {exp.description}"
            )
    else:
        lines.append("  No experience found.")

    # Projects
    lines.append("\nProjects:")
    if projects.exists():
        for proj in projects:
            lines.append(
                f"  - Name: {proj.name}, Description: {proj.description}, Link: {proj.link}, Start: {proj.start_date}, End: {proj.end_date}"
            )
    else:
        lines.append("  No projects found.")

    # Education
    lines.append("\nEducation:")
    if education.exists():
        for edu in education:
            lines.append(
                f"  - Institute: {edu.institute}, Major: {edu.major}, Start: {edu.start_date}, End: {edu.end_date}, Grade: {edu.grade}"
            )
    else:
        lines.append("  No education found.")

    # Certifications
    lines.append("\nCertifications:")
    if certifications.exists():
        for cert in certifications:
            lines.append(
                f"  - Name: {cert.ceritification_name}, Link: {cert.certification_link}, Description: {cert.description}"
            )
    else:
        lines.append("  No certifications found.")

    lines.append("\nPrompt for AI Assistant:")
    # add prompt keep lines in the list
    lines.append(str(prompt))

    return "\n".join(lines)

def get_jobs_for_user(jobs_locations, job_titles, easy_apply="true"):
    # Set default location to Saudi Arabia if no location provided
    if not job_titles:
        return None

    # Prepare API request

    print("##########################################")
    api_url = "https://linkedin-jobs-data-api.p.rapidapi.com/jobs/search"
    headers = {
        "x-rapidapi-key": os.getenv("api_key"),
        "x-rapidapi-host": "linkedin-jobs-data-api.p.rapidapi.com",
    }

    results = []
    # if first_time:
    #     date_posted = "week"
    # else:
    #     date_posted = "day"
    
    # location = "Saudi Arabia"
    date_posted= "week"
    # Loop through all job titles
    for i, title in enumerate(job_titles):
        for location in jobs_locations:
            print("looking for " , title , "in " , location )
            print(i)
            params = {
                "keywords": title,
                "location": location,
                "page_number": 1,
                "easy_apply": easy_apply ,
                "date_posted": date_posted,
            }

            try:
                response = requests.get(api_url, headers=headers, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                jobs = data.get("jobs", data)

                if jobs:
                    results.append({"title": title, "jobs": jobs})

                

                print(f"Successfully fetched jobs for title: {title}")
            except requests.exceptions.HTTPError as e:
                print(f"HTTP error for title {title}: {str(e)}")
            except Exception as e:
                print(f"Unexpected error for title {title}: {str(e)}")

            if i+1>=20:
                    time.sleep(60)

    return results if results else None

def get_and_save_user_jobs(job_titles, jobs_locations, user):
    # Call API for easy apply
    results = get_jobs_for_user(
        job_titles=job_titles, jobs_locations=jobs_locations ,  easy_apply="true",
    )
    print("Save Result Easy Apply Jobs : ", results)
    if results:
        # Save Jobs in Database
        success, msg = save_jobs_from_response(user, results, is_easy_apply="true")
        if not success:
            print("Could not save jobs in db for user: ", user.email)
    else:
        print(
            "No EASY APPLY jOBS FOOUND FOR USER: ",
            user.email,
            "The message returned is: No Jobs",
        )
        print("Skipping Easy Apply Jobs")

    # Call API for easy apply
    results_for_non_easy_apply = get_jobs_for_user(
        job_titles=job_titles, jobs_locations=jobs_locations, easy_apply="false"
    )
    print("save Non easy apply jobs:" , results_for_non_easy_apply)
    if results_for_non_easy_apply:
        # Save non Easy apply to database 
        non_easy_apply_success, msg_non_easy_apply = save_jobs_from_response(
            user, results_for_non_easy_apply, is_easy_apply="false"
        )
        if not non_easy_apply_success:
            print(
                "Could not save non Easy Apply jobs in db for user: ",
                user.email,
                "The message returned is: ",
                msg_non_easy_apply,
            )
    else:
        print("No NON EASY aPPLY jOBS FOUND FOR USER: ", user.email)
        print("Skipping Easy Apply Jobs")

def extract_json(input_string):
    json_objects = re.findall(r"\{.*?\}", input_string, re.DOTALL)

    extracted_jsons = []
    for json_str in json_objects:
        try:
            print(json_str)
            json_object = json.loads(json_str)
            extracted_jsons.append(json_object)
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON: {e} | JSON string: {json_str}")
    return extracted_jsons

def extract_single_json(input_string):
    cleaned = re.sub(r"```json|```", "", input_string, flags=re.IGNORECASE).strip()
    match = re.search(r"\{.*?\}", cleaned, re.DOTALL)

    try:
        if match:
            json_string = match.group()
            print(json_string)
            json_object = json.loads(json_string)
            return json_object
        else:
            print("No JSON object found.")
            return None
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e} | JSON string: {json_string}")
        return None


def extract_and_save_resume_info(user):
    if not user:
        return False, "User id required"

    user_file = UserFiles.objects.filter(user_id=user).first()
    if not user_file:
        return False, "No Resume file found for user"

    file_path = user_file.resumePath
    if not file_path:
        return False, "Resume file path is empty"

    # Always join with MEDIA_ROOT
    full_path = os.path.join(settings.MEDIA_ROOT, file_path)
    print(f"[INFO] Full resume path: {full_path}")

    # Step 1: Read PDF
    try:
        text = read_pdf(full_path)
    except Exception as e:
        return False, f"Failed to read resume PDF: {str(e)}"
    
    # Step 2: Build Prompt
    try:
        prompt = build_prompt_resume_extraction(text)
    except Exception as e:
        return False, f"Failed to build resume extraction prompt: {str(e)}"
    
    response_json = None
    last_error = None

    max_retries = 3 
    for attempt in range(1, max_retries):
        try:
            print(f"[INFO] Attempt {attempt}: calling OpenAI")
            openai_response = openai_chat(prompt)

            print("[INFO] Extracting JSON from OpenAI response")
            response_json = extract_valid_json(openai_response)

            if response_json:
                break  
        except Exception as e:
            last_error = str(e) 
            print(f"[WARN] Attempt {attempt} failed: {last_error}")
            continue

    if not response_json:
        if last_error:
            return False,  f"Failed after {max_retries} attempts: {last_error}"
        return False, f"Failed to extract JSON after {max_retries} OpenAI attempts"

    check, message = save_extracted_resume_info(user, response_json)
    return check, message


def generate_user_preferences(user):
    if not user:
        return False, "User id required"
    try:
        user_details = UserDetails.objects.filter(user_id=user).first()
        skills = user_details.user_skills if user_details else []
        experience = list(UserExperience.objects.filter(user_id=user).values())
        projects = list(UserProjects.objects.filter(user_id=user).values())
        certifications = list(UserCertifications.objects.filter(user_id=user).values())
        prompt = build_prompt_user_preferences(
            user_details if user_details else {},
            skills,
            experience,
            projects,
            certifications,
        )
        gpt_response = openai_chat(prompt)
        preferences = extract_valid_json(gpt_response)
        if not preferences:
            return False, "Failed to extract Json from response"

        UserPreferences.objects.update_or_create(
            user_id=user,
            defaults={
                "job_locations": ["Riyadh, Saudi Arabia","Jeddah, Saudi Arabia","Dammam, Saudi Arabia", "Khobar, Saudi Arabia", "Dhahran, Saudi Arabia","Makkah, Saudi Arabia","Madinah, Saudi Arabia"],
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
    except Exception as e:
        return False, f"Error Exception data: {str(e)}"

    return True, "User preferences generated and saved successfully."


def automation_pipeline_user(user):
    if not user:
        print("user_id required paramter ")

    success, msg = extract_and_save_resume_info(user)
    if not success:
        print(f"Failed to extract resume for user {user.id}: {msg}")
        return

    # 2. Generate user preferences
    success, msg = generate_user_preferences(user)
    if not success:
        print(f"Failed to generate preferences for user {user.id}: {msg}")
        return

    # # 3. Search for jobs (easy apply)

    job_titles, jobs_locations, job_tilte, job_loc = get_jobs_tiltes(user)
    if not job_tilte or not job_loc:
        print("No Titles and locations for user: ", user.email)
        return

    get_and_save_user_jobs(job_titles, jobs_locations, user)


def send_login_error_email(user_email, error_message):
    """
    Sends an HTML email to the user notifying them of a login failure error.
    """
    subject = "🚫 Login Failed - LinkedIn Scraper"
    html_content = f"""
    <html>
    <head>
      <meta charset="UTF-8">
      <title>Login Error Notification</title>
    </head>
    <body style="background-color: #f4f6f9; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0;">
      <div style="max-width: 650px; margin: 40px auto; background-color: #ffffff; border-radius: 10px; box-shadow: 0 10px 30px rgba(0,0,0,0.05); overflow: hidden;">
        <div style="background-color: #b71c1c; padding: 30px; color: white; text-align: center;">
          <h2 style="margin: 0;">⚠️ Login Error Detected</h2>
        </div>
        <div style="padding: 30px 40px;">
          <p style="font-size: 16px; color: #333;">
            Hello,
          </p>
          <p style="font-size: 16px; color: #333;">
            We encountered an issue while attempting to log in to your LinkedIn account:
          </p>
          <div style="margin: 20px 0; padding: 15px 20px; background-color: #ffecec; color: #a94442; border-left: 5px solid #d9534f; font-size: 15px; line-height: 1.6;">
            {error_message}
          </div>
          <p style="font-size: 15px; color: #555;">
            This error prevents us from continuing your job scraping process. Please log in manually to resolve any security or authentication prompts (e.g. captcha, 2FA), and then try again.
          </p>
          <p style="font-size: 15px; color: #555; margin-top: 25px;">
            If you need help, feel free to reply to this email.
          </p>
        </div>
        <div style="background-color: #f0f2f5; text-align: center; padding: 20px; font-size: 13px; color: #999;">
          This is an automated message from <strong>HireOne</strong> – your job search assistant.
        </div>
      </div>
    </body>
    </html>
    """
    try:
        email = EmailMessage(
            subject=subject,
            body=html_content,
            to=[user_email],
            from_email="support@igniteai.ai",
        )
        email.content_subtype = "html"
        email.send(fail_silently=False)
    except Exception as e:
        print(f"could not send email {e}")


def decode_url_encoded_data(encoded_data):
    try:
        from urllib.parse import unquote_plus
        import base64

        if "%" not in encoded_data and "+" not in encoded_data:
            return encoded_data

        decoded_text = unquote_plus(encoded_data)
        return base64.b64encode(decoded_text.encode()).decode()
    except Exception as e:
        print(f"Error decoding URL-encoded data: {e}")
        return None
