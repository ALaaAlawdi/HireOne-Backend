from rest_framework.response import Response
from rest_framework import status as http_status
import os
import re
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
from datetime import timedelta
from .models import UserReports, UserJobs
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


# prompts 
def build_prompt_title_jobs(summary: str,  experience: list , skills: list  ,  projects: list ) -> str: 
    return f"""
    You are an AI agent expert in writing job titles to search from linkedin or other platforms
    You need to make sure that the job titles are related to users skills and summary 
    If a user is an AI developer you should go with the AI based jobs according to his experience
    If he is a Buisness Analyst you will write job titles for a Buisness Analyst
    Now You have this all information to write the keywords for searching
    Users Summary:

    {summary}
    Users Skills
    {skills}
    Now the total experience is to be calaculated by adding the total jobs user has accomplished
    User Experience
    {experience}
    
    You also have to keep the user projects in mind and write job titles to search accordingly
    Here are some of users projects
    {projects}

    Now make sure you always provide with the 20 job titles according to user and keep it in mind that these will be used to search for the jobs directly from linkedin so make them user profile friendly IMPORTANT
    output
    
    "type": "object",
    "properties": 
        "job_titles": 
            "type": "array",
            "items": 
                "type": "string",
                "description": "A potential job title relevant to the resume or candidate profile"
    "required": ["job_titles"]

    Respond ONLY with a valid JSON object matching this schema.
    remove this from the response ```json\n```
    """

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
    replace any placeholder text (e.g., [Your name]) with the extracted data or omit if not available.
    remove remove the ```json and ``` any

    """

def openai_chat(prompt: str, model: str = "gpt-4o", temperature: float = 0.7, max_tokens: int = 4096 ) -> str:

    openai.api_key = os.getenv("OPENAI_API_KEY")
    response = openai.ChatCompletion.create(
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
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + '\n'
    
    # Convert the text to markdown format
    text = convert_to_markdown(text)

    return text.strip()

def get_info_for_jobstiltes(user_id):
    summary = ""
    skills = []
    experience = []
    projects = []

    try:
        details = UserPreferences.objects.filter(user_id=user_id).first()
        if details:
            summary = details.summary or ""
        details = UserDetails.objects.filter(user_id=user_id).first()
        if details:
            skills = details.user_skills or []
        # Experience
        experience_qs = UserExperience.objects.filter(user_id=user_id)
        for exp in experience_qs:
            experience.append({
                "title": exp.title,
                "company": exp.company,
                "description": exp.description,
                "start_date": str(exp.start_date) if exp.start_date else "",
                "end_date": str(exp.end_date) if exp.end_date else "",
            })

        # Projects
        projects_qs = UserProjects.objects.filter(user_id=user_id)
        for proj in projects_qs:
            projects.append({
                "name": proj.name,
                "description": proj.description,
                "link": proj.link,
                "start_date": proj.start_date,
                "end_date": proj.end_date,
            })

    except Exception as e:
        return None, f"Error fetching user profile data: {str(e)}"

    return {
        "summary": summary,
        "skills": skills,
        "experience": experience,
        "projects": projects
    }, None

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
          UserExperience.objects.create(
              user_id=user,
              title=exp.get("title", ""),
              company=exp.get("company", ""),
              # description=exp.get("description", ""),
              start_date=exp.get("start_date", None),
              end_date=exp.get("end_date", None)
          )

      # Save Projects
      for proj in extracted_info.get("Projects", []):
          UserProjects.objects.create(
              user_id=user,
              name=proj.get("name", ""),
              description=proj.get("description", ""),
              link=proj.get("link", ""),
              start_date=proj.get("start_date", ""),
              end_date=proj.get("end_date", "")
          )

      # Save Education
      for edu in extracted_info.get("Education", []):
          UserEducation.objects.create(
              user_id=user,
              institute=edu.get("instituteName", ""),
              major=edu.get("description", ""),
              start_date=edu.get("startDate", ""),
              end_date=edu.get("endDate", ""),
              grade=edu.get("grade", "")
          )

      # Save Certifications
      for cert in extracted_info.get("Certifications", []):
          UserCertifications.objects.create(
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
    - job_locations: list of preferred job locations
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

def save_jobs_from_response(user_id, response):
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
                work_type=job.get("work_type", ""),
                posted_at=job.get("posted_at", ""),
                salary=job.get("salary") or "",
                description=job.get("description", ""),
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

    # Write file to disk
    with open(file_path, "wb+") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    return os.path.join(user_folder_name, file_name)  # relative path for reference

# utils.py

def generate_report_html(frequency, start_date, now, total_jobs, total_easy, percent_easy, applied_easy, percent_applied, non_easy_apply_jobs):
    non_easy_html = ""
    for job in non_easy_apply_jobs:
        non_easy_html += f"""
            <li style="margin-bottom: 10px;">
                <strong>{job.job_title}</strong> at <em>{job.company_name}</em><br>
                <a href="{job.job_url}" style="color: #0056b3; text-decoration: none;" target="_blank">{job.job_url}</a>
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

          const formData = {
            email: document.querySelector('[name="email"]').value,
            first_name: document.querySelector('[name="first_name"]').value,
            last_name: document.querySelector('[name="last_name"]').value,
            position: document.querySelector('[name="position"]').value,
            country_code: document.querySelector('[name="country_code"]').value,
            mobile_number: document.querySelector('[name="mobile_number"]').value,
            nationality: document.querySelector('[name="nationality"]').value,
            english_proficiency: document.querySelector('[name="english_proficiency"]').value,
            arabic_proficiency: document.querySelector('[name="arabic_proficiency"]').value,
            user_skills: document.querySelector('[name="user_skills"]').value.split(',').map(s => s.trim()),
            headline: document.querySelector('[name="headline"]').value,
            summary: document.querySelector('[name="summary"]').value,
            cover_letter: document.querySelector('[name="cover_letter"]').value,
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

