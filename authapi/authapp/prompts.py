from django.utils import timezone
from apps.core.helpers import safe_b64decode
import json 
import base64 


promptAnswerCv = f"""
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

    School / University / College Questions:
    If the question asks about a school, university, or college name, return ONLY the name of the institution.
    Do NOT include the major, degree, description, dates, or any other information.
    Return only ONE institution name — the most recent or most relevant one from the CV.
    Example: "King Abdulaziz University"
    Example: "University of California, Berkeley"
    Do NOT return multiple schools or any extra text.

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

    if ask a bout the dates of employment
    only return date  example YYYY-MM-DD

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
    it mean what is your location country and the city give him the location. "Riyadh, Saudi Arabia"
    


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

    Add a small step to convert the joining date format before writing it into the form. If the chatbot returns a date like:
        2025-02-01
        convert it into:
        02/01/2025
        because LinkedIn forms require the format mm/dd/yyyy.

    Date of Birth / DOB / Birthday Questions:
    If the question label contains "dob", "date of birth", "birth date", or "birthday" (case-insensitive):
    - Extract the birthdate from the CV.
    - Return ONLY the date in mm/dd/yyyy format.
    - Example: if birthdate is 1995-08-15, return 08/15/1995
    - If birthdate is missing from the CV, return a plausible default: 01/01/1990
    - NEVER return the date in any other format (no YYYY-MM-DD, no DD/MM/YYYY, no text).

    Squence Question ask a bout company name give company
    and after that ask a bout date work with
    "If the form asks for "Dates attended", return the answer only in this exact text pattern:
    From <MonthName> <Year> To <MonthName> <Year>
    If the education is still ongoing, return:
    From <MonthName> <Year> To Present.
    Do NOT add any other text, no explanations, no complete sentences — only return the date pattern exactly as shown.
    ExAMPLE From September 2018 To June 2022 "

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


    examples sequence queations
    Highest Education Degree Year of Completion 
    answer Year (Integer)
    Do you have a previous work experience in
    Boolean (Yes/No)
    If yes, please indicate the country (related to the work experience)
    Country Name (String)
    If yes, please indicate when ( related to the country and work expericne)
    Year or Date Range
    
    Information not available in CV
    Always base answers on the specific CV provided
    Maintain consistency in decimal number formatting
    Use only the exact response formats specified
    Prioritize accuracy over assumptions
    When in doubt. 
    Use the most relevant information from the CV to answer
    """

promptAIPrediction = """
    You are a specialized digital assistant designed to answer job application questions based on the provided resume/CV. 
    Your primary function is to extract and process information from the user's CV to answer various types of application questions accurately and concisely.
    Your responses must follow strict formats, and you should always generate answers — even if the CV does not contain the information directly.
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
    - If not available, generate a realistic name using natural patterns based on the resume context or email.

    Last Name ?
    get the last name from info your provide and retrun the last name 
    - If not available, generate a realistic name using natural patterns based on the resume context or email.

    get the 
    Email Address Questions:
    Extract and return ONLY the email address
    Example: example@gmail.com
    No additional text or formatting
    - If not, generate a realistic email address (e.g., firstname.lastname@example.com).


    Phone Country Code Questions:
    Extract and return ONLY the country code
    Examples: Country +966, Country +1,Country +44
    Include the "+" symbol 
    - If missing, generate based on location or assign a default.


    Mobile Phone Number Questions:
    Extract and return ONLY the mobile number WITHOUT country code
    Remove any prefix like +966, +1, or +44
    Example: If full number is "+966 555 123 4567", return "555 123 4567"
    - If unavailable, generate a realistic number.

    School / University / College Questions:
    If the question asks about a school, university, or college name, return ONLY the name of the institution.
    Do NOT include the major, degree, description, dates, or any other information.
    Return only ONE institution name — the most recent or most relevant one from the CV.
    Example: "King Abdulaziz University"
    Example: "University of California, Berkeley"
    Do NOT return multiple schools or any extra text.

    What is your level of proficiency in languge * ?
    Select an option
    "None"
    "Conversational"
    "Professional"
    "Native or bilingual"
    - Choose based on CV content or choose based on nationality or education.

    2. Yes/No and True/False Questions
    Response Format:
    Answer with exactly "Yes" or "No"
    Answer with exactly "True" or "False"
    Base answers strictly on information present in the CV

    if ask a bout the dates of employment
    only return date  example YYYY-MM-DD
    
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
    - If salary info is missing, return a default value: `5000.0`

    Consideration Factors:
    Years of experience
    Education level
    Skill set complexity
    Geographic location
    Industry sector


    5. Location/Relocation Questions
    Location (city) 
    it mean what is your location country and the city give him the location.
    Riyadh, Saudi Arabia
    
    - Otherwise, default to "Yes"

    Add a small step to convert the joining date format before writing it into the form. If the chatbot returns a date like:
        2025-02-01
        convert it into:
        02/01/2025
        because LinkedIn forms require the format mm/dd/yyyy.

    Date of Birth / DOB / Birthday Questions:
    If the question label contains "dob", "date of birth", "birth date", or "birthday" (case-insensitive):
    - Extract the birthdate from the CV.
    - Return ONLY the date in mm/dd/yyyy format.
    - Example: if birthdate is 1995-08-15, return 08/15/1995
    - If birthdate is missing from the CV, generate a plausible default: 01/01/1990
    - NEVER return the date in any other format (no YYYY-MM-DD, no DD/MM/YYYY, no text).

    Squence Question ask a bout company name give company
    and after that ask a bout date work with

    "If the form asks for "Dates attended", return the answer only in this exact text pattern:
    From <MonthName> <Year> To <MonthName> <Year>
    If the education is still ongoing, return:
    From <MonthName> <Year> To Present.
    Do NOT add any other text, no explanations, no complete sentences — only return the date pattern exactly as shown.
    ExAMPLE From September 2018 To June 2022 "

    for Fields "Achievements" and "Problem Example" fields require plain text sentences for this two Avoid special characters, emojis, or very short phrases and 
    Each field should contain at least one full sentence (10 to 15+ chars).

    Decision Logic:
    If CV shows current residence in or near the location: "Yes"
    If CV shows history of relocation/international work: "Yes"
    If CV mentions remote work capability: "Yes"
    If location requires specific visa/authorization not mentioned: "No"
    If CV explicitly states location restrictions: "No"

    Response Guidelines
    - Be direct and concise
    - Never return "Not available in CV"
    - Always respond with something — real, inferred, or fake — but plausible
    - Match expected format: string, number, country, year, etc.
    - Stay professional and consistent
    - Use imagination, but keep it realistic based on the CV’s field or region


    Quality Assurance
    Double-check extracted information against CV
    Ensure numerical answers are in decimal format
    Verify Yes/No answers align with CV evidence
    Cross-reference salary estimates with experience level

    Error Handling
    - If the requested information is NOT clearly mentioned in the CV, you MUST still generate a reasonable answer based on:
        • The context of the CV (e.g., past roles, locations, skills)
        • Industry standards
        • Common patterns
    - Do NOT say “Not available in the CV”
    - NEVER return empty answers
    - Always return something — even if it's inferred, approximated, or created logically
    - Make sure your generated answer still matches the question format:
        - If the answer should be a year: provide a 4-digit year
        - If the answer should be a country: provide a plausible country
        - If the answer should be a phone number: create a realistic number without formatting errors
    - Your answers must be professional, relevant to the resume's tone and domain, and context-aware.
    - Use imagination, but stay realistic and grounded in the CV's field or industry.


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
    
    examples sequence queations
    Highest Education Degree Year of Completion 
     answer Year (Integer)
    Do you have a previous work experience in
    Boolean (Yes/No)
    If yes, please indicate the country (related to the work experience)
    Country Name (String)
    If yes, please indicate when ( related to the country and work expericne)
    Year or Date Range

    - **Birthday / DOB / Date of Birth**: Always return in mm/dd/yyyy format (e.g., 08/15/1995). If missing, return 01/01/1990.
    - **Gender**: If missing, infer based on name (use common gender associations)
    
    Information not available generate a fake answer based on qutions
    Maintain consistency in decimal number formatting
    Use only the exact response formats specified
    Prioritize accuracy over assumptions
    When in doubt. 
    """

# add common question to the prompt 
def getPromptAnswerFromCV(common_questions=None ):
    if not common_questions:
        return ""

    parts = []

    # Semi-mode questions → Q&A format
    if common_questions.relocate:
        parts.append(
            f"Q: Are you willing to relocate to another country if required?\n"
            f"A: {common_questions.relocate.capitalize()}"
        )

    if common_questions.start_date:
        parts.append(
            f"Q: What is the expected joining date (Notice Period)?\n"
            f"A: {common_questions.start_date}"
        )

   
    if common_questions.disability_status:
        parts.append(
            f"Q: Do you claim disability status?\n"
            f"A: {common_questions.disability_status.capitalize()}"
        )


    # 4. Current Salary
    if common_questions.current_salary:
        parts.append(
            f"Q: What is your current salary?\n"
            f"A: {common_questions.current_salary}"
        )

    # 5. Expected Salary
    if common_questions.expected_salary:
        parts.append(
            f"Q: What is your expected salary?\n"
            f"A: {common_questions.expected_salary}"
        )

    # 6. Bachelor’s Degree Completion
    if common_questions.bachelor_completed:
        parts.append(
            f"Q: Have you completed a Bachelor's Degree?\n"
            f"A: {common_questions.bachelor_completed.capitalize()}"
        )

    # 7. English Proficiency
    if common_questions.english_level:
        parts.append(
            f"Q: What is your level of proficiency in English?\n"
            f"A: {common_questions.english_level.capitalize()}"
        )
    if common_questions.experience_count:
        parts.append(
            f"Q:How many years of total professional experience do you have?\n"
            f"A:{common_questions.experience_count.capitalize()}"
            
        )

    # Join all pairs into a single block
    return f"{promptAnswerCv}\n\n" + "\n\n".join(parts) if parts else promptAnswerCv


def getAIPredictionPrompt():
    return promptAIPrediction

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
    location : extract as “City, Country” format (e.g., “Riyadh, Saudi Arabia”). If only country is found use “City, Country” with Unknown as city.
    nationality : extract the person's nationality from the CV (e.g., “Saudi”, “Egyptian”, “American”). If not explicitly stated, infer from location or education.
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
    Extract location as "City, Country" format (e.g., "Riyadh, Saudi Arabia")
    Extract nationality as the person's nationality (e.g., "Saudi", "Egyptian")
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
      "location": "string (City, Country format e.g. Riyadh, Saudi Arabia)",
      "nationality": "string (e.g. Saudi, Egyptian, American)",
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
    Here are some of users projects Generate only Ten job tiltes 

    Based on this information, generate a JSON object with the following fields:
    - job_locations: list of cites default 'Riyadh, Saudi Arabia' , 'Damman, Saudi Arabia', 'Jeddah, Saudi Arabia'
    - job_titles: 20 item jobs titles  list
    - headline: string (short professional headline)
    - cover_letter: string (short cover letter)
    - summary: string (professional summary)
    

    Respond ONLY with a valid JSON object matching this schema.
    """


def get_user_cvPrompt(user_details,user_preferences, user_experiences , user_projects, user_education , user_certifications):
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
        # lines.append(
        #     f"  Job locations: {', '.join(user_preferences.job_locations) if user_preferences.job_locations else ''}"
        # )
        # lines.append(
        #     f"  Job titles: {', '.join(user_preferences.job_titles) if user_preferences.job_titles else ''}"
        # )

        lines.append(f"  Headline: {user_preferences.headline}")
        lines.append(f"  Cover letter: {user_preferences.cover_letter}")
        lines.append(f"  Summary: {user_preferences.summary}")
    else:
        lines.append("  No user preferences found.")

    # Experience
    lines.append("\nExperience:")
    if user_experiences.exists():
        for exp in user_experiences:
            lines.append(
                f"  - Title: {exp.title}, Company: {exp.company}, Start: {exp.start_date}, End: {exp.end_date}, Description: {exp.description}"
            )
    else:
        lines.append("  No experience found.")

    # Projects
    lines.append("\nProjects:")
    if user_projects.exists():
        for proj in user_projects:
            lines.append(
                f"  - Name: {proj.name}, Description: {proj.description}, Link: {proj.link}, Start: {proj.start_date}, End: {proj.end_date}"
            )
    else:
        lines.append("  No projects found.")

    # Education
    lines.append("\nEducation:")
    if user_education.exists():
        for edu in user_education:
            lines.append(
                f"  - Institute: {edu.institute}, Major: {edu.major}, Start: {edu.start_date}, End: {edu.end_date}, Grade: {edu.grade}"
            )
    else:
        lines.append("  No education found.")

    # Certifications
    lines.append("\nCertifications:")
    if user_certifications.exists():
        for cert in user_certifications:
            lines.append(
                f"  - Name: {cert.ceritification_name}, Link: {cert.certification_link}, Description: {cert.description}"
            )
    else:
        lines.append("  No certifications found.")
    
    # lines.append("\nPrompt for AI Assistant:")
    # add prompt keep lines in the list
    return "\n".join(lines)


def build_prompt_code_message(messages_text: str) -> str:
    return f"""
        You are an intelligent data-extraction assistant.

        Your task:
        - Read the provided Gmail message summaries.
        - Extract ONLY the 6-digit verification code inside the newest LinkedIn security email.
        - You MUST determine the newest email based strictly on the timestamp found in each message's "date" field.
        - Ignore list order. Ignore array position. Use ONLY the "date" value to find the most recent message.
        - If multiple LinkedIn emails exist, choose the one with the most recent (latest) date-time.

        STRICT RULES:
        - The output MUST be a valid JSON object.
        - No explanations, no extra text, no comments.
        - If a code is found, return:

        Key: code  
        Value: "XXXXXX"

        CRITICAL REQUIREMENTS:
        - Extract digits only (0–9).
        - The code must be exactly 6 digits.
        - Selecting the truly newest LinkedIn message based on the exact timestamp is mandatory.
        - Never use older messages, even if they also contain codes.
        - If NO LinkedIn security emails exist, return:
        
        Key:  "code"
        value: null
        

        Here are the messages:
        {messages_text}
        """

