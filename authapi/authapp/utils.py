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
from .models import User, UserDetails, UserExperience, UserProjects, UserEducation, UserCertifications
from django.conf import settings
import os
import uuid

def build_response(
    message="No message found",
    status=False,
    status_code=500,
    response=None,
    http_status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR
):
    return Response({
        "message": message,
        "status": status,
        "status_code": status_code,
        "response": response
    }, status=http_status_code)

# prompts 
def build_prompt_title_jobs(summary: str, skills: list  , experience: list , projects: list ) -> str:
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
    the date alawys in It must be in YYYY-MM-DD format.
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
      "LANGUAGES": [
        {{
          "language": "string",
          "proficiency": "string"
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


# Function to save extracted resume information into the database
def save_extracted_resume_info(user_id, extracted_info):

    user = User.objects.get(id=user_id)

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
            "nationality": extracted_info.get("nationality", "")
        }
    )

    # Save Experiences
    for exp in extracted_info.get("Experience", []):
        UserExperience.objects.create(
            user_id=user,
            title=exp.get("title", ""),
            # company=exp.get("company", ""),
            description=exp.get("description", ""),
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

        )
def generate_reference(user_id, uploaded_file):
    if not user_id or not uploaded_file:
        return None

    user_folder_name = f"user_{user_id}"
    folder_path = os.path.join(settings.MEDIA_ROOT, user_folder_name)
    os.makedirs(folder_path, exist_ok=True)

    file_name = f"cv_{uuid.uuid4()}.pdf"
    file_path = os.path.join(folder_path, file_name)

    # Write file to disk
    with open(file_path, 'wb+') as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    return os.path.join(user_folder_name, file_name)  # relative path for reference
