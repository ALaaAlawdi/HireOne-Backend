from concurrent.futures import ThreadPoolExecutor, as_completed
from rest_framework.response import Response
from rest_framework import status as http_status
from .llms import openai_chat , deepseek_chat
from pathlib import Path
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Tuple
import asyncio
from queue import Queue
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
    User,
    UserDetails,
    UserExperience,
    UserProjects,
    UserCertifications,
    UserFiles,
    UserFilesRag,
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
        
        ascii_encoded = encoded.encode("ascii")
        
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



def scrape_and_save_jobs_for_title(user: User) -> tuple:
    """
    Scrape and save jobs for a user based on their preferences using thread-safe operations.
    
    Args:
        user: User object
        
    Returns:
        tuple: (success: bool, message: str)
    """
    user_id = user.id
    logger.info(f"Starting job scraping for user {user_id}")
    
    # Get user job preferences
    jobs_titles, jobs_location, title_exist, location_exist = get_jobs_tiltes(user_id)
    
    # Validate required parameters
    if not user or not title_exist or not location_exist:
        logger.error(
            f"scrape_and_save_jobs_for_title missing required parameters for user {user_id}"
        )
        return False, "Missing required parameters"
    
    try:
        logger.debug(
            f"scrape_and_save_jobs_for_title Starting job scraping for user {user_id}"
        )
        
        # Thread-safe results collection
        results_lock = threading.Lock()
        all_results = []
        errors = []
        
        def scrape_single_job(title: str, location: str, is_easy_apply: bool) -> dict:
            """Worker function to scrape a single job configuration."""
            try:
                # Create new event loop for this thread
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                result = loop.run_until_complete(
                    run_linkedin_scraper(
                        keywords=title,
                        location=location,
                        time_filter="past_week",
                        limit=25,
                        easy_apply=is_easy_apply,
                    )
                )
                
                loop.close()
                
                logger.info(f"Result for {title} - {location} - Easy Apply: {is_easy_apply}")
                
                # Save jobs to database (thread-safe)
                with results_lock:
                    success, message = save_jobs_from_response(user, result)
                    if success:
                        logger.info(
                            f"Jobs saved for title '{title}' and location '{location}': {message}"
                        )
                        return {"success": True, "title": title, "location": location, "message": message}
                    else:
                        return {"success": False, "title": title, "location": location, "error": message}
                        
            except Exception as e:
                error_msg = f"Error scraping {title} - {location}: {str(e)}"
                logger.error(error_msg, extra={"user_id": user_id})
                with results_lock:
                    errors.append(error_msg)
                return {"success": False, "title": title, "location": location, "error": str(e)}
        
        # Generate all task combinations
        tasks = []
        for title in jobs_titles:
            for location in jobs_location:
                for is_easy_apply in [True, False]:
                    tasks.append((title, location, is_easy_apply))
        
        # Use ThreadPoolExecutor for parallel execution
        max_workers = min(len(tasks), 10)  # Limit concurrent threads
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_task = {
                executor.submit(scrape_single_job, title, location, is_easy_apply): 
                (title, location, is_easy_apply)
                for title, location, is_easy_apply in tasks
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_task):
                task_info = future_to_task[future]
                try:
                    result = future.result()
                    with results_lock:
                        all_results.append(result)
                except Exception as e:
                    error_msg = f"Thread error for {task_info}: {str(e)}"
                    logger.error(error_msg, extra={"user_id": user_id})
                    with results_lock:
                        errors.append(error_msg)
        
        # Determine final status
        successful_tasks = sum(1 for r in all_results if r.get("success", False))
        total_tasks = len(tasks)
        
        if successful_tasks == total_tasks:
            return True, f"Job scraping completed successfully ({successful_tasks}/{total_tasks} tasks)"
        elif successful_tasks > 0:
            return True, f"Job scraping partially completed ({successful_tasks}/{total_tasks} tasks). Errors: {len(errors)}"
        else:
            return False, f"Job scraping failed. Errors: {'; '.join(errors[:3])}"
        
    except Exception as e:
        logger.error(
            f"scrape_and_save_jobs_for_title Error during scraping: {str(e)}", 
            extra={"user_id": user_id}
        )
        return False, f"Error during scraping: {str(e)}"


# Alternative: Simple threading approach without ThreadPoolExecutor
def scrape_and_save_jobs_for_title_simple(user: User) -> tuple:
    """
    Simple threading version using manual thread management.
    """
    user_id = user.id
    logger.info(f"Starting job scraping for user {user_id}")
    
    jobs_titles, jobs_location, title_exist, location_exist = get_jobs_tiltes(user_id)
    
    if not user or not title_exist or not location_exist:
        logger.error(f"Missing required parameters for user {user_id}")
        return False, "Missing required parameters"
    
    try:
        results_lock = threading.Lock()
        results_queue = Queue()
        threads = []
        
        def worker(title: str, location: str, is_easy_apply: bool):
            """Thread worker function."""
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                result = loop.run_until_complete(
                    run_linkedin_scraper(
                        keywords=title,
                        location=location,
                        time_filter="past_week",
                        limit=100,
                        easy_apply=is_easy_apply,
                    )
                )
                loop.close()
                
                with results_lock:
                    success, message = save_jobs_from_response(user, result)
                    results_queue.put((success, message, title, location))
                    
            except Exception as e:
                logger.error(f"Worker error: {str(e)}", extra={"user_id": user_id})
                results_queue.put((False, str(e), title, location))
        
        # Create and start threads
        for title in jobs_titles:
            for location in jobs_location:
                for is_easy_apply in [True, False]:
                    thread = threading.Thread(
                        target=worker,
                        args=(title, location, is_easy_apply),
                        daemon=False
                    )
                    threads.append(thread)
                    thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Collect results
        successful = 0
        while not results_queue.empty():
            success, message, title, location = results_queue.get()
            if success:
                successful += 1
                logger.info(f"Jobs saved for '{title}' - '{location}': {message}")
        
        return True, f"Job scraping completed ({successful}/{len(threads)} successful)"
        
    except Exception as e:
        logger.error(f"Error during scraping: {str(e)}", extra={"user_id": user_id})
        return False, f"Error during scraping: {str(e)}"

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
        success, msg = scrape_and_save_jobs_for_title(user)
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

    