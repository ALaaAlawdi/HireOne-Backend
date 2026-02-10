from rest_framework.response import Response
from rest_framework import status as http_status
from .llms import openai_chat , deepseek_chat
from pathlib import Path

import os
import re
import base64
import io
from urllib.parse import unquote_plus
import base64
import asyncio

# load env
from dotenv import load_dotenv
load_dotenv()

import pdfplumber
import re
from .models import (
    JobStatus,
    User,
    UserDetails,
    UserExperience,
    UserProjects,
    UserCertifications,
    UserFiles,
    UserFilesRag,
    UserJobs,
    UserPreferences
)
from .job_search import run_linkedin_scraper

from django.conf import settings
from .prompts import build_prompt_resume_extraction , get_user_cvPrompt , build_prompt_user_preferences, build_prompt_code_message
from .crud.user import ( get_user_details , get_or_update_userDetails, update_or_create_userExperience, 
                        update_or_create_userProjects, update_or_create_userEducation , update_or_create_userCertifications, update_or_create_user_preferences)
from .crud.jobs import save_jobs_from_response , get_jobs_tiltes
import requests
import time
from typing import Any
import os
import uuid
import json
from .models import User
from .logger import setup_logger
import base64
import binascii
from uuid import uuid4
from .knowledge_center.rag import KnowledgeCenter


logger = setup_logger(__name__)

def safe_b64encode(text: str) -> str:
    return base64.b64encode(text.encode()).decode()

def safe_b64decode(encoded: str) -> str:
    try:
        print(encoded)
        ascii_encoded = encoded.encode("ascii")
        print(ascii_encoded)
        return base64.b64decode(ascii_encoded).decode("utf-8")
    except (binascii.Error, UnicodeEncodeError, UnicodeDecodeError, ValueError):
        return encoded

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

def convert_to_markdown(text):
    logger.info("Convert file to markdown ")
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

    try:
        with open(file_path, "rb") as f:
            encoded_data = f.read()
    except Exception as e:
        logger.error("Error reading the file", extra={"file_path": file_path})
        raise ValueError(f"Failed to open file {file_path}: {e}")
    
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

    logger.info("Successfully reading file", extra={"file_path": file_path})

    return text.strip()

# Convert date string to YYYY-MM-DD format
def extract_and_save_resume_info(user):
    # workflow of upload cv and extract info 

    if not user:
        logger.error("extract_and_save_resume_info called without a user_id parameter")
        return False, "User id required"
        
    user_file = UserFiles.objects.filter(user_id=user).first()
    if not user_file:
        logger.warning("No resume file found for user", extra={"user_id": user.id})
        return False, "No Resume file found for user"

    file_path = user_file.resumePath
    if not file_path:
        logger.warning("Resume file path is empty", extra={"user_id": user.id})
        return False, "Resume file path is empty"

    print(f"settings medai: {settings.MEDIA_ROOT} settings: {settings.BASE_DIR}" )

    rel_path = str(file_path).lstrip("/\\")
    full_path = Path(settings.BASE_DIR) / rel_path
    
    # Step 1: Read PDF
    try:
        text = read_pdf(full_path)
    except Exception as e:
        logger.exception("Failed to read resume PDF", extra={"user_id": user.id})
        return False, f"Failed to read resume PDF: {str(e)}"
    
    # Step 2: Build Prompt
    try:
        prompt = build_prompt_resume_extraction(text)
    except Exception as e:
        logger.exception("Failed to build resume extraction prompt", extra={"user_id": user.id})
        return False, f"Failed to build resume extraction prompt: {str(e)}"
    
    response_json = None
    last_error = None
    # Step 3: Llms Extract & Valied the json 
    max_retries = 3 
    for attempt in range(1, max_retries):
        try:
            logger.info("Calling OpenAI for resume extraction", extra={"user_id": user.id, "attempt": attempt})
            openai_response = openai_chat(prompt)

            logger.debug("Extracting JSON from OpenAI response", extra={"user_id": user.id, "attempt": attempt})
            response_json = extract_valid_json(openai_response)

            if response_json:
                break  

        except Exception as e:
            last_error = str(e) 
            logger.warning(f"OpenAI call failed user_id: {user.id}, attempt: {attempt}, error: {last_error}")
            continue
    
    if not response_json:
        logger.error("Failed to extract JSON after retries", extra={"user_id": user.id, "max_retries": max_retries, "last_error": last_error})
        if last_error:
            return False,  f"Failed after {max_retries} attempts: {last_error}"
        return False, f"Failed to extract JSON after {max_retries} OpenAI attempts"
    
    # Step 4 : Save the info of user
    check, message = save_extracted_resume_info(user, response_json)
    if check:
        logger.info("Resume info saved successfully", extra={"user_id": user.id})
    else:
        logger.error("Failed to save extracted resume info", extra={"user_id": user.id, "detail": message})
    return check, message

# Function to save extracted resume information into the database
def save_extracted_resume_info(user, extracted_info):
    logger.info("Saving extracted resume info ", extra={"user_id": user })
    try:
        # Save UserDetails (update or create)
        get_or_update_userDetails(user=user , extracted_info=extracted_info)
        # Save User Experiences
        update_or_create_userExperience(user=user, extracted_info=extracted_info)
        # Save User Projects
        update_or_create_userProjects(user=user , extracted_info=extracted_info)
        # save user education
        update_or_create_userEducation(user=user, extracted_info=extracted_info)
        # Save Certifications
        update_or_create_userCertifications(user=user , extracted_info=extracted_info)

        return True, "Resume information saved successfully."
    except User.DoesNotExist:
        logger.error("User not found", extra={"user_id": user})
        return False, "User not found."
    except Exception as e:
        logger.exception("Unexpected error while saving resume information", extra={"user_id": user})
        return False, f"An error occurred: {str(e)}"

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

def generate_reference(user_id, uploaded_file):

    if not user_id or not uploaded_file:
        logger.error("generate_reference the user_id or uploaded_file not exsits")
        return None
    
    user_folder_name = f"user_{str(user_id).strip()}"
    
    folder_path = os.path.join(settings.MEDIA_ROOT, user_folder_name)
    os.makedirs(folder_path, exist_ok=True)
    
    file_name = f"cv_{uuid.uuid4()}.pdf"
    file_path = os.path.join(folder_path, file_name)

    logger.info(f"generate_reference File Name : {file_name} File path: {file_path}")

    # Write file to disk
    try:
        with open(file_path, "wb") as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)

    except Exception as e:
        logger.error("generate_reference Error writing file " , extra={"user_id": user_id , "detail": e})

    logger.info("generate_reference successfully writting file", extra={"file_path":file_path })

    return f"{settings.MEDIA_URL}{user_folder_name}/{file_name}"

def get_user_cv_text(user_id,  system_prompt ):
    """
    Fetches and formats all user data from various tables into a readable template.
    """
    user_details, user_preferences, user_experiences , user_projects, user_education , user_certifications = get_user_details(user_id)

    return get_user_cvPrompt(
        user_details,
        user_preferences, 
        user_experiences , 
        user_projects, 
        user_education ,
        user_certifications,
        system_prompt)

def scrape_and_save_jobs_for_title(
    user: User,
    job_title: str,
    location: str,
    is_easy_apply: bool = True
) -> tuple:
    """
    Scrapes jobs for a specific title and location using LinkedIn scraper,
    and saves each job individually to the database.
    
    Args:
        user: User object
        job_title: Job title to search for
        location: Location to search in
        is_easy_apply: Filter for easy apply jobs (default: True)
    
    Returns:
        Tuple of (success: bool, message: str, jobs_count: int)
    """
    if not user or not job_title or not location:
        logger.error(
            "scrape_and_save_jobs_for_title missing required parameters",
            extra={"user_id": user.id if user else None, "title": job_title, "location": location}
        )
        return False, "Missing required parameters", 0
    
    try:
        logger.info(
            "Starting job scraping for user",
            extra={"user_id": user.id, "job_title": job_title, "location": location, "easy_apply": is_easy_apply}
        )
        
        # Call the LinkedIn scraper asynchronously
        jobs = asyncio.run(
            run_linkedin_scraper(
                keywords=job_title,
                location=location,
                time_filter="past_week",
                limit=5,
                easy_apply=is_easy_apply
            )
        )
        
        if not jobs:
            logger.warning(
                "No jobs found for search",
                extra={"user_id": user.id, "job_title": job_title, "location": location}
            )
            return True, f"No jobs found for '{job_title}' in {location}", 0
        
        # Save each job individually
        jobs_saved = 0
        for job in jobs:
            # Skip jobs with errors
            if "error" in job:
                logger.warning(
                    "Skipping job with error",
                    extra={"user_id": user.id, "error": job.get("error")}
                )
                continue
            
            job_url = job.get("job_url")
            if not job_url:
                logger.warning(
                    "Job missing URL, skipping",
                    extra={"user_id": user.id, "job_title": job.get("job_title")}
                )
                continue
            
            # Check for duplicates
            if UserJobs.objects.filter(user_id=user, job_url=job_url).exists():
                logger.debug(
                    "Duplicate job found, skipping",
                    extra={"user_id": user.id, "job_url": job_url}
                )
                continue
            
            try:
                # Get the ACTUAL is_easy_apply flag from the scraper
                actual_is_easy_apply = job.get("is_easy_apply", False)
                
                # Create and save individual job record with ACTUAL values
                user_job = UserJobs.objects.create(
                    user_id=user,
                    job_title=job.get("job_title", ""),
                    company_name=job.get("company_name", ""),
                    company_url=job.get("company_url", ""),
                    location=job.get("location", ""),
                    job_url=job_url,
                    apply_url=job.get("apply_url", ""),
                    work_type=job.get("work_type", "unknown"),
                    posted_at=job.get("posted_at", ""),
                    salary=job.get("salary", ""),
                    description=job.get("description", ""),
                    is_easy_apply=actual_is_easy_apply  # Use actual flag from scraper
                )
                print(f"show status is easy apply {actual_is_easy_apply} ")
                # Set appropriate status based on ACTUAL is_easy_apply flag
                if actual_is_easy_apply:
                    user_job.status = JobStatus.IN_PROGRESS
                else:
                    user_job.status = JobStatus.DIRECT_APPLY
                
                user_job.save()
                jobs_saved += 1
                
                logger.debug(
                    "Job saved successfully",
                    extra={"user_id": user.id, "job_id": user_job.id, "job_title": user_job.job_title}
                )
                
            except Exception as e:
                logger.error(
                    "Failed to save job",
                    extra={
                        "user_id": user.id,
                        "job_url": job_url,
                        "job_title": job.get("job_title"),
                        "error": str(e)
                    }
                )
                continue
        
        message = f"Successfully saved {jobs_saved} jobs for '{job_title}' in {location}"
        logger.info(message, extra={"user_id": user.id})
        return True, message, jobs_saved
        
    except Exception as e:
        logger.error(
            "Error during job scraping",
            extra={
                "user_id": user.id,
                "job_title": job_title,
                "location": location,
                "error": str(e)
            },
            exc_info=True
        )
        return False, f"Failed to scrape jobs: {str(e)}", 0

def get_and_save_user_jobs(user: User) -> tuple:
    """
    Retrieves job titles and locations for a user from preferences,
    scrapes jobs for each combination, and saves them individually.
    
    Args:
        user: User object
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    if not user:
        logger.error("get_and_save_user_jobs called without user")
        return False, "User is required"
    
    try:
        # Get job titles and locations from user preferences
        user_preferences = UserPreferences.objects.filter(user_id=user).first()
        if not user_preferences:
            logger.warning(
                f"No preferences found for user user_id {user.id}, email: {user.email}"
            )
            return False, f"No job preferences found for user {user.id}"
        
        job_titles = user_preferences.job_titles or []
         

        job_locations = user_preferences.job_locations or ["Riyadh, Saudi Arabia","Damam, Saudi Arabia","Khobar, Saudi Arabia","Dhahran, Saudi Arabia","Makkah, Saudi Arabia","Madinah, Saudi Arabia","Taif, Saudi Arabia","Yanbu, Saudi Arabia","Jubail, Saudi Arabia"]
        
        if not job_titles or not job_locations:
            logger.warning(
                "Missing job titles or locations in preferences",
                extra={"user_id": user.id, "has_titles": bool(job_titles), "has_locations": bool(job_locations)}
            )
            return False, "Job titles and locations are required"
        
        logger.info(
            "Starting job search and save process",
            extra={
                "user_id": user.id,
                "email": user.email,
                "num_titles": len(job_titles),
                "num_locations": len(job_locations)
            }
        )
        
        total_jobs_saved = 0
        failed_searches = []
        
        # Process Easy Apply jobs first
        logger.info("Processing Easy Apply jobs", extra={"user_id": user.id})
        for location in job_locations:
            for job_title in job_titles:
                success, message, jobs_count = scrape_and_save_jobs_for_title(
                    user=user,
                    job_title=job_title,
                    location=location,
                    is_easy_apply=True
                )
                
                if success:
                    total_jobs_saved += jobs_count
                else:
                    failed_searches.append({
                        "title": job_title,
                        "location": location,
                        "error": message
                    })
                
                # Anti-detection delay
                time.sleep(2)
        
                success, message, jobs_count = scrape_and_save_jobs_for_title(
                    user=user,
                    job_title=job_title,
                    location=location,
                    is_easy_apply=False
                )
                
                if success:
                    total_jobs_saved += jobs_count
                else:
                    failed_searches.append({
                        "title": job_title,
                        "location": location,
                        "error": message
                    })
                
                # Anti-detection delay
                time.sleep(2)
        
        # Log summary
        if failed_searches:
            logger.warning(
                "Some searches failed",
                extra={"user_id": user.id, "failed_count": len(failed_searches), "failures": failed_searches}
            )
        
        summary_message = f"Job search completed. Total jobs saved: {total_jobs_saved}"
        logger.info(summary_message, extra={"user_id": user.id, "total_jobs": total_jobs_saved})
        
        return True, summary_message
        
    except Exception as e:
        logger.error(
            "Error in get_and_save_user_jobs",
            extra={"user_id": user.id, "email": user.email, "error": str(e)},
            exc_info=True
        )
        return False, f"Error processing jobs: {str(e)}"

def generate_user_preferences(user):

    if not user:
        logger.error(f"generate_user_preferences user id not exsits ")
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
            logger.error(f"generate_user_preferencs no preferencs for  user id {user.id} ")
            return False, "Failed to extract Json from response"

        update_or_create_user_preferences(user , preferences)
    except Exception as e:
        logger.error(f"generate_user_preferencs  exception error message error {e}")
        return False, f"Error Exception data: {str(e)}"
    
    logger.info("generate_user_preferencs User preferences generated and saved successfully")
    return True, "User preferences generated and saved successfully."

def automation_pipeline_user(user):
    """
    Executes the complete automation pipeline for a user:
    1. Extracts and saves resume information
    2. Generates user preferences
    3. Searches and saves job listings
    
    Args:
        user: User object
    """
    if not user:
        logger.error("automation_pipeline_user called without user")
        return
    
    try:
        # Step 1: Extract and save resume info
        logger.info("Step 1: Extracting resume information", extra={"user_id": user.id})
        success, msg = extract_and_save_resume_info(user)
        if not success:
            logger.error(
                "Failed to extract resume",
                extra={"user_id": user.id, "email": user.email, "detail": msg}
            )
            return

        # Step 2: Generate user preferences
        logger.info("Step 2: Generating user preferences", extra={"user_id": user.id})
        success, msg = generate_user_preferences(user)
        if not success:
            logger.error(
                "Failed to generate preferences",
                extra={"user_id": user.id, "email": user.email, "detail": msg}
            )
            return

        # Step 3: Search for and save jobs
        logger.info("Step 3: Searching and saving jobs", extra={"user_id": user.id})
        success, msg = get_and_save_user_jobs(user)
        if not success:
            logger.error(
                "Failed to save user jobs",
                extra={"user_id": user.id, "email": user.email, "detail": msg}
            )
            return
        
        logger.info(
            "Automation pipeline completed successfully",
            extra={"user_id": user.id, "email": user.email}
        )
        
    except Exception as e:
        logger.error(
            "Error in automation pipeline",
            extra={"user_id": user.id, "email": user.email, "error": str(e)},
            exc_info=True
        )

def decode_url_encoded_data(encoded_data):
    try:
        if "%" not in encoded_data and "+" not in encoded_data:
            return encoded_data

        decoded_text = unquote_plus(encoded_data)
        return base64.b64encode(decoded_text.encode()).decode()
    except Exception as e:
        print(f"Error decoding URL-encoded data: {e}")
        return None
    
def extract_code_linkedin_message(messages):
    logger.info(f"Extract LinkedIn verification code from messages{messages}")
    messages_text = ""
    for m in messages:
            messages_text += (
    f"From: {m.get('from')}\n"
    f"Subject: {m.get('subject')}\n"
    f"Snippet: {m.get('snippet')}\n"
    f"Date: {m.get('date')}\n\n"
    )


    prompt = build_prompt_code_message(messages_text)

    
    try:
        response_text = openai_chat(prompt)
        result = extract_valid_json(response_text)
    except Exception as e:
        logger.error(f"Error extracting LinkedIn code: {str(e)}")
        result = {"code": None, "error": str(e)}

    return result

# generate user rag file
def generate_user_text_rag( user_id: int )-> tuple:
    """
    Fetches user data and builds prompt for RAG querying.
    """

    try:
        # --------------------------------------------
        # 1. Gather user data
        # --------------------------------------------
        user_details, user_preferences, user_experiences , user_projects, user_education , user_certifications = get_user_details(user_id)
        rag_text = get_user_cvPrompt(
            user_details,
            user_preferences,
            user_experiences,
            user_projects,
            user_education,
            user_certifications,
        )

        # Unique filename per user (avoid overwrite)
        filename = f"user_{user_id}_rag_{uuid4().hex}.txt"
        logger.info(f"Generating RAG file for user {user_id} with filename {filename}")
        file_path = os.path.join(settings.RAG_FILES_ROOT, filename)
        
        # Save file
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(rag_text)
        
        UserFilesRag.objects.update_or_create(
            user_id=user_id,
            file_name=filename,
            defaults={"file_path": file_path}
        )

        
        kc =  KnowledgeCenter(collection_name=filename)
        status , message = asyncio.run( kc.add_document( document_path = file_path ) )
        
        logger.info(f"RAG file generated for user {user_id} at {file_path}")
        return  status , message
    except Exception as e:
        logger.error(f"Error generating RAG file for user {user_id}: {str(e)}")
        return  False , f"Error generating RAG file: {str(e)}"

    