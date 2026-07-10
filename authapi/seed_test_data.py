
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'authapi.settings.base')
django.setup()

from django.contrib.auth.models import User
from apps.linkedin.models import UserLinkedInAccountCredentials
from apps.jobs.models import UserJobs, JobStatus
from apps.profiles.models import UserFiles
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile

def seed():
    # Create test user
    user, created = User.objects.get_or_create(
        username='testuser',
        email='testuser@example.com',
        defaults={'is_staff': True, 'is_superuser': True}
    )
    if created:
        user.set_password('testpassword')
        user.save()
    
    # Create LinkedIn account for user
    UserLinkedInAccountCredentials.objects.get_or_create(
        user_id=user,
        defaults={
            'linkedin_email': 'testuser@example.com',
            'linkedin_password': 'testpassword',
            'is_authorized': True
        }
    )
    
    from apps.linkedin.models import SmoothAccount
    SmoothAccount.objects.get_or_create(
        user=user,
        defaults={
            'smooth_email': 'testuser@example.com',
            'smooth_password': 'testpassword',
            'is_linkedin_active': True
        }
    )
    
    # Create a dummy resume file
    resume_content = b"Dummy PDF content"
    resume_name = "dummy_resume.pdf"
    resume_path = os.path.join("resumes", resume_name)
    
    # Ensure directory exists
    os.makedirs(os.path.join(os.getcwd(), "media", "resumes"), exist_ok=True)
    
    # Save file to media storage
    if not default_storage.exists(resume_path):
        default_storage.save(resume_path, ContentFile(resume_content))

    # Create UserFiles record
    UserFiles.objects.get_or_create(
        user_id=user,
        defaults={
            'resumePath': resume_path,
            'resumeName': resume_name
        }
    )

    # Create some dummy Easy Apply jobs
    jobs_data = [
        {
            'job_title': 'Python Developer',
            'company_name': 'Tech Corp',
            'job_url': 'https://www.linkedin.com/jobs/view/123456789/',
            'is_easy_apply': True,
            'status': JobStatus.NOT_APPLIED
        },
        {
            'job_title': 'Django Engineer',
            'company_name': 'Web Solutions',
            'job_url': 'https://www.linkedin.com/jobs/view/987654321/',
            'is_easy_apply': True,
            'status': JobStatus.NOT_APPLIED
        }
    ]
    
    for job_info in jobs_data:
        UserJobs.objects.get_or_create(
            user_id=user,
            job_url=job_info['job_url'],
            defaults=job_info
        )

    print(f"Seeded test user (id={user.pk}) and 2 jobs.")

if __name__ == "__main__":
    seed()
