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

    return text


def read_pdf(file_path: str) -> str:
    text = ""

    with open(file_path, "rb") as f:
        encoded_data = f.read()

    try:
        # Use BytesIO to simulate a file in memory
        with pdfplumber.open(io.BytesIO(encoded_data)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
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
            print(f"Failed to save UserDetails: {e}")

        # Save Experiences
        for exp in extracted_info.get("Experience", []):
            UserExperience.objects.update_or_create(
                user_id=user,
                title=exp.get("title", ""),
                company=exp.get("company", ""),
                description=exp.get("description", ""),
                start_date=format_to_yyyy_mm_dd(exp.get("start_date", None)),
                end_date=format_to_yyyy_mm_dd(exp.get("end_date", None)),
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
        return False, "User not found."
    except Exception as e:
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
        return None  # Changed to return None for non-string inputs

    # Remove markdown code block markers
    if "```" in response_text:
        response_text = re.sub(
            r"```json|```", "", response_text, flags=re.IGNORECASE
        ).strip()

    # Try full parse first
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        pass

    # Find all potential JSON objects (non-greedy)
    json_candidates = re.findall(r"\{.*?\}", response_text, flags=re.DOTALL)
    for candidate in json_candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue  # Try next match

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
                    user_jobs.status = "In Progress"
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
    direct_apply = jobs.filter(is_easy_apply=False)
    applied_easy = easy_apply_jobs.filter(status=JobStatus.APPLIED).count()
    in_progress_easy = easy_apply_jobs.filter(status=JobStatus.IN_PROGRESS).count()
    failed_easy = easy_apply_jobs.filter(status=JobStatus.ERROR).count()

    direct_jobs = jobs.filter(is_easy_apply=False)

    # Get easy_apply_jobs as list if full report is required later
    return {
        "total_jobs": total_jobs,
        "applied_easy": applied_easy,
        "direct_apply": direct_apply,
        "in_progress_easy": in_progress_easy,
        "failed_easy": failed_easy,
        "easy_apply_jobs": list(easy_apply_jobs),      # full list
        "direct_jobs": list(direct_jobs),              # full list
    }

def generate_report_html(frequency, start_date, now, report_data, report_type):
    total_jobs = report_data["total_jobs"]
    applied_easy = report_data["applied_easy"]
    direct_jobs = len(report_data["direct_jobs"])
    successful = report_data.get("successful_easy", 2)
    in_progress = report_data.get("in_progress_easy", 0)
    failed = report_data.get("failed_easy", 6)
    non_easy_apply_jobs = report_data["direct_jobs"]

    def render_metric_card(label, value, color="#77E58F", icon="📊"):
        return f"""
            <div style="flex: 1; min-width: 200px; padding: 24px; margin: 8px; border-radius: 12px; 
                        background: linear-gradient(135deg, #ffffff 0%, #f8fafd 100%); 
                        box-shadow: 0 4px 12px rgba(0,0,0,0.08); text-align: center; border: 1px solid #e8eef7;">
                <div style="font-size: 24px; margin-bottom: 8px;">{icon}</div>
                <div style="font-size: 14px; color: #666; margin-bottom: 8px; font-weight: 500;">{label}</div>
                <div style="font-size: 28px; font-weight: bold; color: {color};">{value}</div>
            </div>
        """

    def render_easy_apply_breakdown():
        total_easy = successful + in_progress + failed
        success_rate = (successful / total_easy * 100) if total_easy > 0 else 0
        
        return f"""
            <div style="margin-top: 30px;">
                <h3 style="font-size: 20px; color: #333; margin-bottom: 20px; display: flex; align-items: center;">
                    <span style="margin-right: 10px;">📈</span>Easy Apply Status Breakdown
                </h3>
                
                <!-- Success Rate Banner -->
                <div style="background: linear-gradient(90deg, #4caf50, #66bb6a); color: white; padding: 16px; 
                            border-radius: 8px; text-align: center; margin-bottom: 20px;">
                    <div style="font-size: 16px; font-weight: 600;">Success Rate: {success_rate:.1f}%</div>
                    <div style="font-size: 13px; opacity: 0.9;">({successful} successful out of {total_easy} total)</div>
                </div>

                <!-- Status Cards -->
                <div style="display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between;">
                    <div style="flex: 1; min-width: 150px; background: #e8f5e8; border: 2px solid #4caf50; 
                                border-radius: 10px; padding: 16px; text-align: center;">
                        <div style="font-size: 24px; margin-bottom: 8px;">✅</div>
                        <div style="font-size: 13px; color: #2e7d32; font-weight: 600; margin-bottom: 4px;">SUCCESSFUL</div>
                        <div style="font-size: 22px; font-weight: bold; color: #2e7d32;">{successful}</div>
                    </div>
                    
                    <div style="flex: 1; min-width: 150px; background: #fff3e0; border: 2px solid #f39c12; 
                                border-radius: 10px; padding: 16px; text-align: center;">
                        <div style="font-size: 24px; margin-bottom: 8px;">⏳</div>
                        <div style="font-size: 13px; color: #ef6c00; font-weight: 600; margin-bottom: 4px;">IN PROGRESS</div>
                        <div style="font-size: 22px; font-weight: bold; color: #ef6c00;">{in_progress}</div>
                    </div>
                    
                    <div style="flex: 1; min-width: 150px; background: #ffebee; border: 2px solid #e74c3c; 
                                border-radius: 10px; padding: 16px; text-align: center;">
                        <div style="font-size: 24px; margin-bottom: 8px;">❌</div>
                        <div style="font-size: 13px; color: #c62828; font-weight: 600; margin-bottom: 4px;">FAILED</div>
                        <div style="font-size: 22px; font-weight: bold; color: #c62828;">{failed}</div>
                    </div>
                </div>
            </div>
        """

    def render_direct_apply_section():
        import random
        
        if not non_easy_apply_jobs:
            return f"""
                <div style="margin-top: 30px;">
                    <h3 style="font-size: 20px; color: #333; margin-bottom: 20px; display: flex; align-items: center;">
                        <span style="margin-right: 10px;">🎯</span>Direct Apply Jobs
                    </h3>
                    <div style="background: #f8f9fa; padding: 20px; border-radius: 8px; text-align: center; color: #666;">
                        No direct apply jobs found for this period.
                    </div>
                </div>
            """
        
        # For short reports, only show the count
        if report_type != "full":
            return f"""
                <div style="margin-top: 30px;">
                    <h3 style="font-size: 20px; color: #333; margin-bottom: 20px; display: flex; align-items: center;">
                        <span style="margin-right: 10px;">🎯</span>Direct Apply Jobs
                    </h3>
                    <div style="background: #fff3e0; border: 1px solid #ff9800; border-radius: 8px; 
                                padding: 20px; text-align: center;">
                        <div style="font-size: 24px; margin-bottom: 8px;">📋</div>
                        <div style="font-size: 18px; font-weight: 600; color: #ef6c00; margin-bottom: 8px;">
                            {len(non_easy_apply_jobs)} Direct Apply Jobs
                        </div>
                        <div style="font-size: 14px; color: #bf360c;">
                            Jobs requiring manual application process
                        </div>
                        <div style="margin-top: 16px;">
                            <a href="https://localhost:5173/full-non-easy-list"
                               style="display: inline-block; background: #ff9800; color: white; padding: 10px 20px; 
                                      border-radius: 6px; text-decoration: none; font-weight: 500;">
                                View All Direct Apply Jobs →
                            </a>
                        </div>
                    </div>
                </div>
            """
        
        # For full reports, show job details
        max_jobs_to_show = 5
        jobs_to_show = random.sample(non_easy_apply_jobs, min(len(non_easy_apply_jobs), max_jobs_to_show))
        jobs_html = ""
        
        for i, job in enumerate(jobs_to_show, 1):
            jobs_html += f"""
                <div style="background: #fff; border: 1px solid #e0e6ed; border-radius: 8px; 
                            padding: 16px; margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between; align-items: start;">
                        <div style="flex: 1;">
                            <div style="font-size: 16px; font-weight: 600; color: #333; margin-bottom: 4px;">
                                {i}. {job.job_title}
                            </div>
                            <div style="font-size: 14px; color: #666; margin-bottom: 8px;">
                                📍 {job.company_name}
                            </div>
                            <a href="{job.job_url}" 
                               style="font-size: 13px; color: #0056b3; text-decoration: none; 
                                      background: #e3f2fd; padding: 4px 8px; border-radius: 4px;" 
                               target="_blank">
                                View Job →
                            </a>
                        </div>
                    </div>
                </div>
            """
            
        show_more = ""
        remaining = len(non_easy_apply_jobs) - len(jobs_to_show)
        if remaining > 0:
            show_more = f"""
                <div style="text-align: center; margin-top: 16px;">
                    <a href="https://localhost:5173/full-non-easy-list"
                       style="display: inline-block; background: #0056b3; color: white; padding: 10px 20px; 
                              border-radius: 6px; text-decoration: none; font-weight: 500;">
                        View {remaining} More Jobs →
                    </a>
                </div>
            """
        
        # Add note about random selection for full reports
        selection_note = f"""
            <div style="background: #fff3cd; border: 1px solid #ffeaa7; border-radius: 6px; 
                        padding: 12px; margin-bottom: 16px; font-size: 13px; color: #856404;">
                <strong>📝 Note:</strong> Showing {len(jobs_to_show)} randomly selected jobs from {len(non_easy_apply_jobs)} total direct apply positions.
            </div>
        """ if len(non_easy_apply_jobs) > max_jobs_to_show else ""
            
        return f"""
            <div style="margin-top: 30px;">
                <h3 style="font-size: 20px; color: #333; margin-bottom: 20px; display: flex; align-items: center;">
                    <span style="margin-right: 10px;">🎯</span>Direct Apply Jobs ({len(non_easy_apply_jobs)} total)
                </h3>
                {selection_note}
                {jobs_html}
                {show_more}
            </div>
        """

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Job Application Report - {frequency.capitalize()}</title>
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
            @media (max-width: 768px) {{
                .metric-cards {{ flex-direction: column; }}
                .status-cards {{ flex-direction: column; }}
            }}
        </style>
    </head>
    <body style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; padding: 20px;">
        <div style="max-width: 900px; margin: 0 auto; background: #ffffff; border-radius: 16px; 
                    overflow: hidden; box-shadow: 0 20px 40px rgba(0,0,0,0.1);">
            
            <!-- Header Section -->
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; 
                        padding: 40px 30px; text-align: center; position: relative;">
                <div style="position: absolute; top: 0; left: 0; right: 0; bottom: 0; 
                            background: rgba(255,255,255,0.05); backdrop-filter: blur(10px);"></div>
                <div style="position: relative; z-index: 1;">
                    <h1 style="font-size: 32px; font-weight: 700; margin-bottom: 8px;">
                        📊 Job Application Report
                    </h1>
                    <div style="font-size: 18px; font-weight: 500; opacity: 0.9; margin-bottom: 12px;">
                        {frequency.capitalize()} Summary
                    </div>
                    <div style="background: rgba(255,255,255,0.2); display: inline-block; padding: 8px 16px; 
                                border-radius: 20px; font-size: 14px;">
                        📅 {start_date.strftime('%b %d, %Y')} → {now.strftime('%b %d, %Y')}
                    </div>
                </div>
            </div>

            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Overview Metrics -->
                <div style="margin-bottom: 40px;">
                    <h2 style="font-size: 24px; color: #333; margin-bottom: 24px; text-align: center;">
                        📈 Application Overview
                    </h2>
                    <div class="metric-cards" style="display: flex; flex-wrap: wrap; justify-content: center; margin: -8px;">
                        {render_metric_card("Total Applications", total_jobs, "#333", "📊")}
                        {render_metric_card("Easy Apply", applied_easy, "#4caf50", "⚡")}
                        {render_metric_card("Direct Apply", direct_jobs, "#ff9800", "🎯")}
                        {render_metric_card("Success Rate", f"{(successful/applied_easy*100):.1f}%" if applied_easy > 0 else "0%", "#2196f3", "🎉")}
                    </div>
                </div>

                <!-- Easy Apply Breakdown -->
                {render_easy_apply_breakdown()}

                <!-- Direct Apply Jobs Section -->
                {render_direct_apply_section()}

                <!-- Summary Insights -->
                <div style="margin-top: 40px; background: linear-gradient(135deg, #f8fafd 0%, #e8f2ff 100%); 
                            border-radius: 12px; padding: 24px; border: 1px solid #e1e8f0;">
                    <h3 style="font-size: 20px; color: #333; margin-bottom: 16px; display: flex; align-items: center;">
                        <span style="margin-right: 10px;">💡</span>Key Insights
                    </h3>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px;">
                        <div style="text-align: center;">
                            <div style="font-size: 14px; color: #666; margin-bottom: 4px;">Applications per Day</div>
                            <div style="font-size: 18px; font-weight: 600; color: #0056b3;">
                                {total_jobs / max((now - start_date).days, 1):.1f}
                            </div>
                        </div>
                        <div style="text-align: center;">
                            <div style="font-size: 14px; color: #666; margin-bottom: 4px;">Easy Apply Ratio</div>
                            <div style="font-size: 18px; font-weight: 600; color: #4caf50;">
                                {(applied_easy/total_jobs*100):.1f}%
                            </div>
                        </div>
                    </div>
                </div>

            </div>

            <!-- Footer -->
            <div style="background: #f8fafd; text-align: center; padding: 20px; border-top: 1px solid #e8eef7;">
                <div style="font-size: 14px; color: #666; margin-bottom: 4px;">
                    Generated by <strong style="color: #0056b3;">HireOne</strong>
                </div>
                <div style="font-size: 12px; color: #999;">
                    Report generated on {now.strftime('%B %d, %Y at %I:%M %p')}
                </div>
            </div>
        </div>
    </body>
    </html>
    """


# def generate_report_html(
#     frequency, start_date, now, total_jobs, applied_easy, non_easy_apply_jobs, report_type
# ):
#     non_easy_html = ""
#     if report_type == "full" :
#         for job in non_easy_apply_jobs[:5]:
#             non_easy_html += f"""
#                 <li style="margin-bottom: 10px;">
#                     <strong>{job.job_title}</strong> at <em>{job.company_name}</em><br>
#                     <a href="{job.job_url}" style="color: #0056b3; text-decoration: none;" target="_blank">{job.job_url}</a>
#                 </li>
#             """

#     # HTML template
#     extra_section = ""
#     if report_type == "full" and len(non_easy_apply_jobs) > 5:
#         extra_section = f"""
#             <div style="text-align: left; margin-top: 20px;">
#                 <a href="https://your-frontend-url.com/full-non-easy-list"
#                 style="display: inline-block; padding: 8px 16px; background-color: #e0e0e0; border-radius: 20px; color: #0056b3; font-weight: bold; text-decoration: none;"
#                 target="_blank">
#                     Show more
#                 </a>
#             </div>
#         """

#     # Core stats
#     stats_html = f"""
#         <table style="width: 100%; border-collapse: collapse; font-size: 16px;">
#             <thead>
#                 <tr style="background-color: #eef2f7;">
#                     <th style="text-align: left; padding: 12px; border-bottom: 2px solid #ccc;">Metric</th>
#                     <th style="text-align: right; padding: 12px; border-bottom: 2px solid #ccc;">Value</th>
#                 </tr>
#             </thead>
#             <tbody>
#                 <tr>
#                     <td style="padding: 12px; border-top: 1px solid #eee;">Total Matched Jobs</td>
#                     <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;"><strong>{total_jobs}</strong></td>
#                 </tr>
#                 <tr>
#                     <td style="padding: 12px; border-top: 1px solid #eee;">Applied Jobs</td>
#                     <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;"><strong>{applied_easy}</strong></td>
#                 </tr>
#             </tbody>
#         </table>
#     """

#     # Only include detailed jobs if full report
#     non_easy_section = ""
#     if report_type == "full":
#         non_easy_section = f"""
#             <div style="margin-top: 40px;">
#                 <h3 style="font-size: 18px; color: #0056b3; border-bottom: 1px solid #ccc; padding-bottom: 8px;">🚫 Non–Easy Apply Jobs</h3>
#                 <ul style="padding-left: 20px; font-size: 15px; color: #444;">
#                     {non_easy_html}
#                 </ul>
#                 {extra_section}
#             </div>
#         """

#     return f"""
#     <html>
#     <head>
#         <meta charset="UTF-8">
#         <title>Job Application Report</title>
#     </head>
#     <body style="margin: 0; padding: 0; background-color: #f2f4f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
#         <div style="max-width: 650px; margin: 40px auto; background: #ffffff; border-radius: 10px; overflow: hidden; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);">
#             <div style="background-color: #0056b3; color: white; padding: 30px 20px;">
#                 <h2 style="margin: 0; font-size: 22px; text-align: center;">📊 Job Application Report ({frequency.capitalize()})</h2>
#             </div>

#             <div style="padding: 30px 40px;">
#                 <p style="font-size: 15px; color: #444; text-align: center; margin-bottom: 30px;">
#                     <strong>Reporting Period:</strong><br>
#                     <span style="color: #222;">{start_date.strftime('%Y-%m-%d')}</span> to
#                     <span style="color: #222;">{now.strftime('%Y-%m-%d')}</span>
#                 </p>
#                 {stats_html}
#                 {non_easy_section}
#             </div>

#             <div style="background-color: #f6f8fb; padding: 20px; text-align: center; font-size: 13px; color: #999;">
#                 This report was generated automatically by <strong>HireOne</strong>.
#             </div>
#         </div>
#     </body>
#     </html>
#     """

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
    location = "Saudi Arabia"
    date_posted= "week"
    # Loop through all job titles
    for i, title in enumerate(job_titles):
        # for location in jobs_locations:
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

    try:
        text = read_pdf(full_path)
        # get the prompt of extract resume
        prompt = build_prompt_resume_extraction(text)
        # give the prompt to gpt 
        openai_response = openai_chat(prompt)
        # paraser the json output
        response_json = extract_valid_json(openai_response)
    except Exception as e:
        return False, f"Failed to extract or parse resume info: {str(e)}"

    if not response_json:
        return False, "Failed to extract json"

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
