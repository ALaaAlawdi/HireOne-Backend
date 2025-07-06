from django.db import models
from django.contrib.auth.models import User

class UserAccounts(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    linkedin_email = models.CharField(max_length=255)
    linkedin_password = models.CharField(max_length=255)

class UserFiles(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    resumePath = models.CharField(max_length=255, null=False, blank=False)
    resumePath = models.CharField(max_length=255, null=False, blank=False)
    resumeName = models.CharField(max_length=255)

class UserPreferences(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    job_locations = models.JSONField()
    job_titles = models.JSONField()
    current_salary = models.DecimalField(max_digits=12, decimal_places=2)
    expected_salary = models.DecimalField(max_digits=12, decimal_places=2)
    notice_period = models.CharField(max_length=255, null=True, blank=True)
    headline = models.TextField(null=True, blank=True)
    cover_letter = models.TextField(null=True, blank=True)
    summary = models.TextField(null=True, blank=True)
    ai_prediction = models.BooleanField(default=True)
    total_experience = models.CharField(max_length=255, null=True, blank=True)
    notice_period = models.CharField(max_length=255, null=True, blank=True)
    headline = models.TextField(null=True, blank=True)
    cover_letter = models.TextField(null=True, blank=True)
    summary = models.TextField(null=True, blank=True)
    ai_prediction = models.BooleanField(default=True)
    total_experience = models.CharField(max_length=255, null=True, blank=True)

class UserDetails(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=255, null=True, blank=True)
    last_name = models.CharField(max_length=255, null=True, blank=True)
    position = models.CharField(max_length=255, null=True, blank=True)
    country_code = models.CharField(max_length=255)
    mobile_number = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    nationality = models.CharField(max_length=255, null=True, blank=True)
    english_proficiency = models.CharField(max_length=255, null=True, blank=True)
    arabic_proficiency = models.CharField(max_length=255, null=True, blank=True)
    nationality = models.CharField(max_length=255, null=True, blank=True)
    english_proficiency = models.CharField(max_length=255, null=True, blank=True)
    arabic_proficiency = models.CharField(max_length=255, null=True, blank=True)
    user_skills = models.JSONField()

class UserExperience(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    company = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

class UserProjects(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    description = models.CharField(max_length=255, null=True, blank=True)
    link = models.CharField(max_length=255, null=True, blank=True)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)
    description = models.CharField(max_length=255, null=True, blank=True)
    link = models.CharField(max_length=255, null=True, blank=True)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)

class UserEducation(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    institute = models.CharField(max_length=255)
    major = models.CharField(max_length=255)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)
    grade = models.CharField(max_length=255, null=True, blank=True)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)
    grade = models.CharField(max_length=255, null=True, blank=True)

class UserCertifications(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    ceritification_name = models.CharField(max_length=255)
    certification_link = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)

class UserJobs(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    job_title = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    company_url = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    job_url = models.CharField(max_length=255)
    work_type = models.CharField(max_length=255)
    posted_at = models.CharField(max_length=255)
    salary = models.CharField(max_length=255)
    description = models.TextField()
    status = models.BooleanField(default=False)



