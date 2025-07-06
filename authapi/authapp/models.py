from django.db import models
from django.contrib.auth.models import User

class UserAccounts(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    linkedin_email = models.CharField(max_length=255)
    linkedin_password = models.CharField(max_length=255)

class UserFiles(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    resumePath = models.CharField(max_length=255)
    resumeName = models.CharField(max_length=255)

class UserPreferences(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    job_locations = models.JSONField()
    job_titles = models.JSONField()
    current_salary = models.DecimalField(max_digits=12, decimal_places=2)
    expected_salary = models.DecimalField(max_digits=12, decimal_places=2)
    notice_period = models.CharField(max_length=255)
    headline = models.TextField()
    cover_letter = models.TextField()
    summary = models.TextField()
    ai_prediction = models.BooleanField()
    total_experience = models.CharField(max_length=255)

class UserDetails(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    position = models.CharField(max_length=255)
    country_code = models.CharField(max_length=255)
    mobile_number = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    nationality = models.CharField(max_length=255)
    english_proficiency = models.CharField(max_length=255)
    arabic_proficiency = models.CharField(max_length=255)
    user_skills = models.JSONField()

class UserDetailsFormModel(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    country_code = models.CharField(max_length=10)
    mobile_number = models.CharField(max_length=20)
    location = models.CharField(max_length=255)
    english_proficiency = models.CharField(max_length=100)
    headline = models.CharField(max_length=255)
    summary = models.TextField()
    cover_letter = models.TextField()
    years_of_experience = models.IntegerField()
    ethnicity = models.CharField(max_length=100)
    current_salary = models.DecimalField(max_digits=12, decimal_places=2)
    expected_salary = models.DecimalField(max_digits=12, decimal_places=2)
    level_of_education = models.CharField(max_length=255)
    notice_period = models.CharField(max_length=100)

class UserExperience(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    company = models.CharField(max_length=255)
    description = models.TextField()
    start_date = models.DateField()
    end_date = models.DateField()

class UserProjects(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    description = models.CharField(max_length=255)
    link = models.CharField(max_length=255)
    start_date = models.CharField(max_length=255)
    end_date = models.CharField(max_length=255)

class UserEducation(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    institute = models.CharField(max_length=255)
    major = models.CharField(max_length=255)
    start_date = models.CharField(max_length=255)
    end_date = models.CharField(max_length=255)
    grade = models.CharField(max_length=255)

class UserCertifications(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    ceritification_name = models.CharField(max_length=255)
    certification_link = models.CharField(max_length=255)
    description = models.TextField()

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
    status = models.BooleanField()



