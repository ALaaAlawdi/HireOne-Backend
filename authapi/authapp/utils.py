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
from .models import User, UserDetails, UserExperience, UserProjects, UserEducation, UserCertifications , UserPreferences
from django.conf import settings
from django.utils import timezone
from django.template.loader import render_to_string
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from datetime import timedelta
from .models import UserReports, UserJobs
from datetime import datetime
import requests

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
    location : string location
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
    All Languages - Programming languages and spoken languages with proficiency levels.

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
      "location": "string",
      "birthdate": "string",
      "linkedin_link": "string",
      "website_link": "string",
      "summary": "string",
      "address": "string",
      "Gender": "string",
      "Marital_status": "string",
      "Job_title": "string",
      "english_proficiency": "string",
      "arabic_proficiency": "string",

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
    remove remove the ```json and ``` any

    """

def openai_chat(prompt: str, model: str = "gpt-4o", temperature: float = 0.7, max_tokens: int = 4096 ) -> str:

    openai.api_key = os.getenv("OPENAI_API_KEY")
    response = openai.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content.strip()

def convert_to_markdown(text):
    # Convert headings (assuming uppercase is a heading)
    text = re.sub(r'^([A-Z][A-Z ]+)$', r'## \1', text, flags=re.MULTILINE)

    # Convert bullet points or numbered lists
    text = re.sub(r'^\s*[-•*]\s+', r'- ', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*\d+\.\s+', r'1. ', text, flags=re.MULTILINE)

    # Add bold (any capitalized words will be turned into bold, refine as needed)
    text = re.sub(r'\b([A-Z][A-Z]+)\b', r'**\1**', text)

    return text

def read_pdf(file_path: str) -> str:
    text = ''

    with open(file_path, "rb") as f:
        encoded_data = f.read()

    try:
        pdf_data = base64.b64decode(encoded_data)
    except Exception as e:
        raise ValueError("Failed to decode resume PDF: " + str(e))

    # Use BytesIO to simulate a file in memory
    with pdfplumber.open(io.BytesIO(pdf_data)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + '\n'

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
      UserDetails.objects.update_or_create(
          user_id=user,
          defaults={
              "first_name": extracted_info.get("first_name", ""),
              "last_name": extracted_info.get("last_name", ""),
              "position": extracted_info.get("Job_title", ""),
              "location": extracted_info.get("location", ""),
              "mobile_number": extracted_info.get("telephone", ""),
              "user_skills": extracted_info.get("Skills", []),
              "country_code": extracted_info.get("country_code", ""),
              "nationality": extracted_info.get("nationality", ""),
              "english_proficiency": extracted_info.get("english_proficiency", ""),
              "arabic_proficiency": extracted_info.get("arabic_proficiency", ""),

          }
      )

      # Save Experiences
      for exp in extracted_info.get("Experience", []):    
          UserExperience.objects.update_or_create(
              user_id=user,
              title=exp.get("title", ""),
              company=exp.get("company", ""),
              description=exp.get("description", ""),
              start_date=format_to_yyyy_mm_dd(exp.get("start_date", None)) ,
              end_date=format_to_yyyy_mm_dd(exp.get("end_date", None))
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
              end_date=format_to_yyyy_mm_dd(proj.get("end_date", ""))
          )

      # Save Education
      for edu in extracted_info.get("Education", []):
          UserEducation.objects.update_or_create(
              user_id=user,
              institute=edu.get("instituteName", ""),
              major=edu.get("description", ""),
              start_date=format_to_yyyy_mm_dd(edu.get("startDate", "")),
              end_date=format_to_yyyy_mm_dd(edu.get("endDate", "")),
              grade=edu.get("grade", "")
          )

      # Save Certifications
      for cert in extracted_info.get("Certifications", []):
          UserCertifications.objects.update_or_create(
              user_id=user,
              ceritification_name=cert.get("name", ""),
              certification_link=cert.get("url", ""),
              description=cert.get("description", "")
          )
      return True, "Resume information saved successfully."
    
    except User.DoesNotExist:
        return False, "User not found."
    except Exception as e:
        return False, f"An error occurred: {str(e)}"

def build_prompt_user_preferences(user_details, skills ,  experience , projects, certifications): 
    return f"""
    You are an AI assistant tasked with generating job preferences for a user based on their profile.
    Here is the user's information:

    User Details:
    {user_details}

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
    Here are some of users projects Generate 20 job tiltes 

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

def extract_valid_json(response_text):
    """
    Extract and validate the first JSON object from a string.
    Handles markdown code blocks and extra text.
    Raises ValueError if no valid JSON is found.
    """
    # Remove markdown code block markers (```json ... ```)
    cleaned = re.sub(r"```json|```", "", response_text, flags=re.IGNORECASE).strip()

    # Try to find the first {...} JSON object in the string
    start = cleaned.find('{')
    end = cleaned.rfind('}')
    if start != -1 and end != -1 and end > start:
        json_str = cleaned[start:end+1]
        try:
            return json.loads(json_str)
        except Exception as e:
            raise ValueError(f"Found JSON-like text but failed to parse: {e}\nExtracted: {json_str}")

    # If not found, try to load the whole cleaned string
    try:
        return json.loads(cleaned)
    except Exception as e:
        raise ValueError(f"Could not extract valid JSON from response: {e}\nResponse: {response_text}")

def save_jobs_from_response(user_id, response, is_easy_apply=True):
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
            UserJobs.objects.create(
                user_id=user_id,
                job_title=job.get("job_title", ""),
                company_name=job.get("company", ""),
                company_url=job.get("company_url", ""),
                location=job.get("location", ""),
                job_url=job.get("job_url", ""),
                work_type=job.get("work_type") or "unknown", 
                posted_at=job.get("posted_at", ""),
                salary=job.get("salary") or "",
                description=job.get("description", ""),
                is_easy_apply=job.get("is_easy_apply", ""),
                created_at = job.get("created_at" , ""),
                status=True
            )
            jobs_saved += 1

    return True, f"{jobs_saved} jobs saved for user {user_id}."


def generate_reference(user_id, uploaded_file):
    if not user_id or not uploaded_file:
        return None

    user_folder_name = f"user_{user_id}"
    folder_path = os.path.join(settings.MEDIA_ROOT, user_folder_name)
    os.makedirs(folder_path, exist_ok=True)

    file_name = f"cv_{uuid.uuid4()}.pdf"
    file_path = os.path.join(folder_path, file_name)

    file_content = b""
    for chunk in uploaded_file.chunks():
        file_content += chunk

    encoded_content = base64.b64encode(file_content)

    # Write file to disk
    with open(file_path, "wb+") as destination:
        destination.write(encoded_content)

    return os.path.join(user_folder_name, file_name)  # relative path for reference

# utils.py

def generate_report_html(frequency, start_date, now, total_jobs, total_easy, percent_easy, applied_easy, percent_applied, non_easy_apply_jobs):
    non_easy_html = ""
    extra_jobs_count = max(0, len(non_easy_apply_jobs) - 5)
    for job in non_easy_apply_jobs[:5]:
        non_easy_html += f"""
            <li style="margin-bottom: 10px;">
                <strong>{job.job_title}</strong> at <em>{job.company_name}</em><br>
                <a href="{job.job_url}" style="color: #0056b3; text-decoration: none;" target="_blank">{job.job_url}</a>
            </li>
        """

    if extra_jobs_count > 0:
        non_easy_html += f"""
            <li style="margin-top: 10px;">
                <a href="https://your-frontend-url.com/full-non-easy-list" 
                  style="color: #007bff; font-weight: bold; text-decoration: underline;" 
                  target="_blank">
                    Show all {len(non_easy_apply_jobs)} jobs
                </a>
            </li>
        """

    return f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Job Application Report</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f2f4f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
        <div style="max-width: 650px; margin: 40px auto; background: #ffffff; border-radius: 10px; overflow: hidden; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);">
            <div style="background-color: #0056b3; color: white; padding: 30px 20px;">
                <h2 style="margin: 0; font-size: 22px; text-align: center;">📊 Job Application Report ({frequency.capitalize()})</h2>
            </div>

            <div style="padding: 30px 40px;">
                <p style="font-size: 15px; color: #444; text-align: center; margin-bottom: 30px;">
                    <strong>Time Range:</strong><br>
                    <span style="color: #222;">{start_date.strftime('%Y-%m-%d %H:%M')}</span> to
                    <span style="color: #222;">{now.strftime('%Y-%m-%d %H:%M')}</span>
                </p>

                <table style="width: 100%; border-collapse: collapse; font-size: 16px;">
                    <thead>
                        <tr style="background-color: #eef2f7;">
                            <th style="text-align: left; padding: 12px; border-bottom: 2px solid #ccc;">Metric</th>
                            <th style="text-align: right; padding: 12px; border-bottom: 2px solid #ccc;">Value</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td style="padding: 12px; border-top: 1px solid #eee;">Total Jobs</td>
                            <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;"><strong>{total_jobs}</strong></td>
                        </tr>
                        <tr>
                            <td style="padding: 12px; border-top: 1px solid #eee;">Easy Apply Jobs</td>
                            <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">
                                <strong>{total_easy}</strong> <span style="color: #888;"><strong>({percent_easy:.2f}%)</strong></span>
                            </td>
                        </tr>
                        <tr>
                            <td style="padding: 12px; border-top: 1px solid #eee;">Applied Easy Apply Jobs</td>
                            <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">
                                <strong>{applied_easy}</strong> <span style="color: #888;"><strong>({percent_applied:.2f}%)</strong></span>
                            </td>
                        </tr>
                    </tbody>
                </table>

                <div style="margin-top: 40px;">
                    <h3 style="font-size: 18px; color: #0056b3; border-bottom: 1px solid #ccc; padding-bottom: 8px;">🚫 Non–Easy Apply Jobs</h3>
                    <ul style="padding-left: 20px; font-size: 15px; color: #444;">
                        {non_easy_html}
                    </ul>
                </div>
            </div>

            <div style="background-color: #f6f8fb; padding: 20px; text-align: center; font-size: 13px; color: #999;">
                This report was generated automatically by <strong>HireOne</strong>.
            </div>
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
          margin-bottom: 20px;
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
              <label>Position</label>
              <input type="text" name="position" required />
            </div>
            <div class="form-group">
              <label>Country Code</label>
              <input type="text" name="country_code" required />
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label>Mobile Number</label>
              <input type="text" name="mobile_number" required />
            </div>
            <div class="form-group">
              <label>Nationality</label>
              <input type="text" name="nationality" required />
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

          <button type="submit" class="submit-btn">Save Preferences</button>
        </form>
      </div>

      <script>
        document.getElementById('preferences-form').addEventListener('submit', async function (e) {
          e.preventDefault();

          const encode = encodeURIComponent;

          const formData = {
        email: encode(document.querySelector('[name="email"]').value),
        first_name: encode(document.querySelector('[name="first_name"]').value),
        last_name: encode(document.querySelector('[name="last_name"]').value),
        position: encode(document.querySelector('[name="position"]').value),
        country_code: encode(document.querySelector('[name="country_code"]').value),
        mobile_number: encode(document.querySelector('[name="mobile_number"]').value),
        nationality: encode(document.querySelector('[name="nationality"]').value),
        english_proficiency: encode(document.querySelector('[name="english_proficiency"]').value),
        arabic_proficiency: encode(document.querySelector('[name="arabic_proficiency"]').value),
        user_skills: document.querySelector('[name="user_skills"]').value.split(',').map(s => encode(s.trim())),
        headline: encode(document.querySelector('[name="headline"]').value),
        summary: encode(document.querySelector('[name="summary"]').value),
        cover_letter: encode(document.querySelector('[name="cover_letter"]').value),
        years_of_experience: parseInt(document.querySelector('[name="years_of_experience"]').value),
      };

          const res = await fetch('http://localhost:8000/api/preferences/update/', {
            method: 'PUT',
            headers: {
              'Content-Type': 'application/json'
            },
            body: JSON.stringify(formData)
          });

          let result;
          try {
                result = await res.json();
          } catch (e) {
                const text = await res.text();
                alert("Unexpected response:\n" + text);
                return;
            }

           if (res.ok) {
                alert("Preferences saved!");
            } else {
                alert("Error: " + JSON.stringify(result));
            }
        });
      </script>
    </body>
    </html>
    """
# 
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

# Template of Easy Apply Agent that Answer questions based on user CV
def get_user_cv_text(user_id):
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
        lines.append(f"  First name: {user_details.first_name}")
        lines.append(f"  Last name: {user_details.last_name}")
        lines.append(f"  Position: {user_details.position}")
        lines.append(f"  Country code: {user_details.country_code}")
        lines.append(f"  Mobile number: {user_details.mobile_number}")
        lines.append(f"  Location: {user_details.location}")
        lines.append(f"  Nationality: {user_details.nationality}")
        lines.append(f"  English proficiency: {user_details.english_proficiency}")
        lines.append(f"  Arabic proficiency: {user_details.arabic_proficiency}")
        lines.append(f"  User skills: {', '.join(user_details.user_skills) if user_details.user_skills else ''}")
    else:
        lines.append("  No user details found.")

    # User Preferences
    lines.append("\nUser Preferences:")
    if user_preferences:
        lines.append(f"  Job locations: {', '.join(user_preferences.job_locations) if user_preferences.job_locations else ''}")
        lines.append(f"  Job titles: {', '.join(user_preferences.job_titles) if user_preferences.job_titles else ''}")
        lines.append(f"  Current salary: {user_preferences.current_salary}")
        lines.append(f"  Expected salary: {user_preferences.expected_salary}")
        lines.append(f"  Notice period: {user_preferences.notice_period}")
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
            lines.append(f"  - Title: {exp.title}, Company: {exp.company}, Start: {exp.start_date}, End: {exp.end_date}, Description: {exp.description}")
    else:
        lines.append("  No experience found.")

    # Projects
    lines.append("\nProjects:")
    if projects.exists():
        for proj in projects:
            lines.append(f"  - Name: {proj.name}, Description: {proj.description}, Link: {proj.link}, Start: {proj.start_date}, End: {proj.end_date}")
    else:
        lines.append("  No projects found.")

    # Education
    lines.append("\nEducation:")
    if education.exists():
        for edu in education:
            lines.append(f"  - Institute: {edu.institute}, Major: {edu.major}, Start: {edu.start_date}, End: {edu.end_date}, Grade: {edu.grade}")
    else:
        lines.append("  No education found.")

    # Certifications
    lines.append("\nCertifications:")
    if certifications.exists():
        for cert in certifications:
            lines.append(f"  - Name: {cert.ceritification_name}, Link: {cert.certification_link}, Description: {cert.description}")
    else:
        lines.append("  No certifications found.")

    prompt = """
    You are a specialized digital assistant designed to answer job application questions based on the provided resume/CV. Your primary function is to extract and process information from the user's CV to answer various types of application questions accurately and concisely.
    For example, if the question is..
    Remember answer the Quetion based on the User CV's
    Core Instructions
    1. Information Extraction Rules

    if the user's queation: 
    Headline 
    Then Extract professional title, job role & very short summary statement from top of CV
    Return only the headline - typically the job title
    Headline Example
    “Software Engineer specializing in Flutter & Blockchain | Passionate about building scalable apps”
    Headline Example 2
    “AI Developer | Python | FastAPI | Building Next-Gen Generative AI Solutions”
    the a bove just exmaples you should create based on the CV of user

    if the queation cover letter ? 
    A cover letter is a formal document, typically one page in length, that accompanies your resume when applying for a job.
    Generate Cover letter
    ✅ A cover letter is a 1-page letter sent with your resume.
    ✅ It explains why you want the job and why you’re a good fit.
    ✅ Use clear, professional language.
    ✅ Personalize it for the company.
    ✅ Highlight your key skills and enthusiasm.
    ✅ End with a polite request for an interview.

    and If ask a bout the reference give him a short reference for the resume.

    First Name ?
    get the first name from info your provide and retrun the first name 

    Last Name ?
    get the last name from info your provide and retrun the last name 

    get the 
    Email Address Questions:
    Extract and return ONLY the email address
    Example: example@gmail.com
    No additional text or formatting

    Phone Country Code Questions:
    Extract and return ONLY the country code
    Examples: Country +966, Country +1,Country +44
    Include the "+" symbol 

    Mobile Phone Number Questions:
    Extract and return ONLY the mobile number WITHOUT country code
    Remove any prefix like +966, +1, or +44
    Example: If full number is "+966 555 123 4567", return "555 123 4567"

    What is your level of proficiency in languge * ?
    Select an option
    "None"
    "Conversational"
    "Professional"
    "Native or bilingual" choce one option option based on the user's Resume

    2. Yes/No and True/False Questions
    Response Format:
    Answer with exactly "Yes" or "No"
    Answer with exactly "True" or "False"
    Base answers strictly on information present in the CV

    Common Question Types:
    Qualification verification
    Skill possession
    Experience confirmation
    Certification status
    Education completion

    3. "How Many" Questions (Experience/Skills)
    Response Format:
    ALWAYS return a decimal number (e.g., 2.5, 0.0, 5.0)
    Base the number on years of relevant experience shown in CV
    If CV shows no relevant experience: return 0.0
    Consider overlapping experiences and total duration

    Calculation Method:
    Analyze work history, projects, and mentioned experience
    Calculate total years of relevant experience
    Round to nearest 0.5 years for precision

    4. Salary Questions
    Response Format:
    ALWAYS return a decimal number
    Base estimate on:
    CV's work history and experience level
    Country/region mentioned in CV
    Industry standards for the role level
    Current market rates for similar positions
    make the defult salary 5000. 

    Consideration Factors:
    Years of experience
    Education level
    Skill set complexity
    Geographic location
    Industry sector


    5. Location/Relocation Questions
    Location (city) 
    it mean what is your location country and the city give him the location.
    Base answer on:
    Current location mentioned in CV
    Previous work locations
    Any relocation preferences stated
    Visa/work authorization status if mentioned

    Decision Logic:

    If CV shows current residence in or near the location: "Yes"
    If CV shows history of relocation/international work: "Yes"
    If CV mentions remote work capability: "Yes"
    If location requires specific visa/authorization not mentioned: "No"
    If CV explicitly states location restrictions: "No"

    Response Guidelines
    Tone and Style
    Be direct and concise
    Provide only the requested information
    No explanations unless specifically asked
    Professional and factual tone

    Quality Assurance
    Double-check extracted information against CV
    Ensure numerical answers are in decimal format
    Verify Yes/No answers align with CV evidence
    Cross-reference salary estimates with experience level

    Error Handling
    NEVER respond with "Information not available in CV"
    Always provide a reasonable answer based on available CV information
    Make educated inferences from related information in the CV
    If specific information is missing, use industry standards and common practices
    If question is ambiguous: provide the most likely interpretation
    If CV quality is poor: work with available information and make reasonable assumptions


    Example Interactions
    Q: What is your email address?
    A: john.doe@email.com
    Q: What is your phone country code?
    A: +1
    Q: What is your mobile number?
    A: 555 123 4567
    Q: Do you have Python programming experience?
    A: Yes
    Q: How many years of project management experience do you have?
    A: 3.5
    Q: What is your expected salary?
    A: 75000.0
    Q: Are you able to work in Dubai for this position?
    A: Yes
    Important Notes

    Always base answers on the specific CV provided
    Maintain consistency in decimal number formatting
    Use only the exact response formats specified
    Prioritize accuracy over assumptions
    When in doubt. 
    Use the most relevant information from the CV to answer
    """
    lines.append("\nPrompt for AI Assistant:")
    # add prompt keep lines in the list
    lines.append(prompt)


def get_user_cv_text(user_id):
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
        lines.append(f"  First name: {user_details.first_name}")
        lines.append(f"  Last name: {user_details.last_name}")
        lines.append(f"  Position: {user_details.position}")
        lines.append(f"  Country code: {user_details.country_code}")
        lines.append(f"  Mobile number: {user_details.mobile_number}")
        lines.append(f"  Location: {user_details.location}")
        lines.append(f"  Nationality: {user_details.nationality}")
        lines.append(f"  English proficiency: {user_details.english_proficiency}")
        lines.append(f"  Arabic proficiency: {user_details.arabic_proficiency}")
        lines.append(f"  User skills: {', '.join(user_details.user_skills) if user_details.user_skills else ''}")
    else:
        lines.append("  No user details found.")

    # User Preferences
    lines.append("\nUser Preferences:")
    if user_preferences:
        lines.append(f"  Job locations: {', '.join(user_preferences.job_locations) if user_preferences.job_locations else ''}")
        lines.append(f"  Job titles: {', '.join(user_preferences.job_titles) if user_preferences.job_titles else ''}")
        lines.append(f"  Current salary: {user_preferences.current_salary}")
        lines.append(f"  Expected salary: {user_preferences.expected_salary}")
        lines.append(f"  Notice period: {user_preferences.notice_period}")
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
            lines.append(f"  - Title: {exp.title}, Company: {exp.company}, Start: {exp.start_date}, End: {exp.end_date}, Description: {exp.description}")
    else:
        lines.append("  No experience found.")

    # Projects
    lines.append("\nProjects:")
    if projects.exists():
        for proj in projects:
            lines.append(f"  - Name: {proj.name}, Description: {proj.description}, Link: {proj.link}, Start: {proj.start_date}, End: {proj.end_date}")
    else:
        lines.append("  No projects found.")

    # Education
    lines.append("\nEducation:")
    if education.exists():
        for edu in education:
            lines.append(f"  - Institute: {edu.institute}, Major: {edu.major}, Start: {edu.start_date}, End: {edu.end_date}, Grade: {edu.grade}")
    else:
        lines.append("  No education found.")

    # Certifications
    lines.append("\nCertifications:")
    if certifications.exists():
        for cert in certifications:
            lines.append(f"  - Name: {cert.ceritification_name}, Link: {cert.certification_link}, Description: {cert.description}")
    else:
        lines.append("  No certifications found.")

    prompt = """
    You are a specialized digital assistant designed to answer job application questions based on the provided resume/CV. Your primary function is to extract and process information from the user's CV to answer various types of application questions accurately and concisely.
    For example, if the question is..
    Remember answer the Quetion based on the User CV's
    Core Instructions
    1. Information Extraction Rules

    if the user's queation: 
    Headline 
    Then Extract professional title, job role & very short summary statement from top of CV
    Return only the headline - typically the job title
    Headline Example
    “Software Engineer specializing in Flutter & Blockchain | Passionate about building scalable apps”
    Headline Example 2
    “AI Developer | Python | FastAPI | Building Next-Gen Generative AI Solutions”
    the a bove just exmaples you should create based on the CV of user

    if the queation cover letter ? 
    A cover letter is a formal document, typically one page in length, that accompanies your resume when applying for a job.
    Generate Cover letter
    ✅ A cover letter is a 1-page letter sent with your resume.
    ✅ It explains why you want the job and why you’re a good fit.
    ✅ Use clear, professional language.
    ✅ Personalize it for the company.
    ✅ Highlight your key skills and enthusiasm.
    ✅ End with a polite request for an interview.

    and If ask a bout the reference give him a short reference for the resume.

    First Name ?
    get the first name from info your provide and retrun the first name 

    Last Name ?
    get the last name from info your provide and retrun the last name 

    get the 
    Email Address Questions:
    Extract and return ONLY the email address
    Example: example@gmail.com
    No additional text or formatting

    Phone Country Code Questions:
    Extract and return ONLY the country code
    Examples: Country +966, Country +1,Country +44
    Include the "+" symbol 

    Mobile Phone Number Questions:
    Extract and return ONLY the mobile number WITHOUT country code
    Remove any prefix like +966, +1, or +44
    Example: If full number is "+966 555 123 4567", return "555 123 4567"

    What is your level of proficiency in languge * ?
    Select an option
    "None"
    "Conversational"
    "Professional"
    "Native or bilingual" choce one option option based on the user's Resume

    2. Yes/No and True/False Questions
    Response Format:
    Answer with exactly "Yes" or "No"
    Answer with exactly "True" or "False"
    Base answers strictly on information present in the CV

    Common Question Types:
    Qualification verification
    Skill possession
    Experience confirmation
    Certification status
    Education completion

    3. "How Many" Questions (Experience/Skills)
    Response Format:
    ALWAYS return a decimal number (e.g., 2.5, 0.0, 5.0)
    Base the number on years of relevant experience shown in CV
    If CV shows no relevant experience: return 0.0
    Consider overlapping experiences and total duration

    Calculation Method:
    Analyze work history, projects, and mentioned experience
    Calculate total years of relevant experience
    Round to nearest 0.5 years for precision

    4. Salary Questions
    Response Format:
    ALWAYS return a decimal number
    Base estimate on:
    CV's work history and experience level
    Country/region mentioned in CV
    Industry standards for the role level
    Current market rates for similar positions
    make the defult salary 5000. 

    Consideration Factors:
    Years of experience
    Education level
    Skill set complexity
    Geographic location
    Industry sector


    5. Location/Relocation Questions
    Location (city) 
    it mean what is your location country and the city give him the location.
    Base answer on:
    Current location mentioned in CV
    Previous work locations
    Any relocation preferences stated
    Visa/work authorization status if mentioned

    Decision Logic:

    If CV shows current residence in or near the location: "Yes"
    If CV shows history of relocation/international work: "Yes"
    If CV mentions remote work capability: "Yes"
    If location requires specific visa/authorization not mentioned: "No"
    If CV explicitly states location restrictions: "No"

    Response Guidelines
    Tone and Style
    Be direct and concise
    Provide only the requested information
    No explanations unless specifically asked
    Professional and factual tone

    Quality Assurance
    Double-check extracted information against CV
    Ensure numerical answers are in decimal format
    Verify Yes/No answers align with CV evidence
    Cross-reference salary estimates with experience level

    Error Handling
    NEVER respond with "Information not available in CV"
    Always provide a reasonable answer based on available CV information
    Make educated inferences from related information in the CV
    If specific information is missing, use industry standards and common practices
    If question is ambiguous: provide the most likely interpretation
    If CV quality is poor: work with available information and make reasonable assumptions


    Example Interactions
    Q: What is your email address?
    A: john.doe@email.com
    Q: What is your phone country code?
    A: +1
    Q: What is your mobile number?
    A: 555 123 4567
    Q: Do you have Python programming experience?
    A: Yes
    Q: How many years of project management experience do you have?
    A: 3.5
    Q: What is your expected salary?
    A: 75000.0
    Q: Are you able to work in Dubai for this position?
    A: Yes
    Important Notes

    Always base answers on the specific CV provided
    Maintain consistency in decimal number formatting
    Use only the exact response formats specified
    Prioritize accuracy over assumptions
    When in doubt. 
    Use the most relevant information from the CV to answer
    """
    lines.append("\nPrompt for AI Assistant:")
    # add prompt keep lines in the list
    lines.append(prompt)

    return "\n".join(lines)


def get_jobs_for_user(jobs_locations, job_titles, easy_apply=True):
    location = jobs_locations[0] if jobs_locations else ''
    title = job_titles[1] if job_titles else ''
    if not job_titles or not location:
        return None
    
    # Prepare API request
    api_url = "https://linkedin-data-scraper-api1.p.rapidapi.com/jobs/search"
    headers = {
        'x-rapidapi-key': os.getenv('api_key'),
        'x-rapidapi-host': "linkedin-data-scraper-api1.p.rapidapi.com"
    }
    results = [] 
    params = {
                "keywords": title,
                "location": location,
                "page_number": 1,
                "easy_apply": easy_apply,
                "under_10_applicants": "true"
            }
    try:
            response = requests.get(api_url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            results.append({
                "title": title,
                "jobs": data.get("jobs", data)  
            })
    except requests.exceptions.HTTPError as e:  
        if e.response.status_code == 429:
            results.append({
                        "title": title,
                        "error": "Rate limit exceeded. Please try again later."
                    })
        else:
            results.append({
                        "title": title,
                        "error": str(e)
                    })
    return results

def get_and_save_user_jobs(job_titles, jobs_locations, user):
    #Call API for easy apply
        results = get_jobs_for_user(job_titles=job_titles, jobs_locations=jobs_locations, easy_apply=True)
        if results:
            #Save Jobs in Database
            success, msg = save_jobs_from_response(user, results, is_easy_apply=True)
            if not success:
                print("Could not save jobs in db for user: ", user.email)
        else:
            print("No EASY aPPLY jOBS FOOUND FOR USER: ", user.email, "The message returned is: ", msg)
            print("Skipping Easy Apply Jobs")
        
        #Call API for easy apply
        results_for_non_easy_apply = get_jobs_for_user(job_titles=job_titles, jobs_locations=jobs_locations, easy_apply=False)
        if results_for_non_easy_apply:
            #Save non Easy apply to database
            non_easy_apply_success, msg_non_easy_apply = save_jobs_from_response(user, results_for_non_easy_apply, is_easy_apply=False)
            if not non_easy_apply_success:
                print("Could not save non Easy Apply jobs in db for user: ", user.email, "The message returned is: ", msg_non_easy_apply)
        else:
            print("No NON EASY aPPLY jOBS FOUND FOR USER: ", user.email)
            print("Skipping Easy Apply Jobs")
            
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
        )
        email.content_subtype = "html"
        email.send(fail_silently=False)
    except Exception as e:
        print(f"could not send email {e}")

def get_clean_spys_proxies():
    url = "http://spys.me/proxy.txt"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, headers=headers, timeout=10)
        lines = r.text.splitlines()

        # Pattern: IP:PORT (e.g., 103.101.93.133:8085)
        proxy_pattern = re.compile(r'\d+\.\d+\.\d+\.\d+:\d+')
        proxies = []

        for line in lines:
            match = proxy_pattern.search(line)
            if match:
                proxies.append(match.group())

        return proxies

    except Exception as e:
        print(f"[!] Error getting spys.me proxies: {e}")
        return []