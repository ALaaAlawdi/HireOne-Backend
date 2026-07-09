from django.db import models
from django.contrib.auth.models import User


class LocationFilterChoices(models.TextChoices):
    ALL = "all", "All Locations"
    SELECTED = "selected", "Selected Locations"


ANSWER_MODE = (
    ("ai", "AI"),
    ("semi", "Semi"),
)
YES_NO_DEPENDS = (
    ("yes", "Yes"),
    ("no", "No"),
    ("depends", "Depends"),
)
YES_NO = (
    ("yes", "Yes"),
    ("no", "No"),
)


class UserFiles(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    resumePath = models.CharField(max_length=255, null=False, blank=False)
    resumeName = models.CharField(max_length=255)
    
    class Meta:
        db_table = 'authapp_userfiles'


class UserPreferences(models.Model):
    user_id = models.OneToOneField(User, on_delete=models.CASCADE)
    job_locations = models.JSONField()
    job_titles = models.JSONField()
    headline = models.TextField(null=True, blank=True)
    cover_letter = models.TextField(null=True, blank=True)
    summary = models.TextField(null=True, blank=True)
    location_filter = models.CharField(
        max_length=20,
        choices=LocationFilterChoices.choices,
        default=LocationFilterChoices.SELECTED,
    )

    class Meta:
        db_table = 'authapp_userpreferences'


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
    user_skills = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'authapp_userdetails'


class UserExperience(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    company = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'authapp_userexperience'


class UserProjects(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=500)
    description = models.CharField(max_length=1000, null=True, blank=True)
    link = models.CharField(max_length=500, null=True, blank=True)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'authapp_userprojects'


class UserEducation(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    institute = models.CharField(max_length=255)
    major = models.CharField(max_length=255)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)
    grade = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'authapp_usereducation'


class UserCertifications(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    ceritification_name = models.CharField(max_length=255)
    certification_link = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'authapp_usercertifications'


class UserCommonQuestions(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="common_questions")
    answer_mode = models.CharField(max_length=10, choices=ANSWER_MODE, default="ai")
    relocate = models.CharField(max_length=10, choices=YES_NO_DEPENDS, null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    current_salary = models.CharField(max_length=50, null=True, blank=True)
    expected_salary = models.CharField(max_length=50, null=True, blank=True)
    bachelor_completed = models.CharField(max_length=3, choices=YES_NO, null=True, blank=True)
    english_level = models.CharField(max_length=20, null=True, blank=True)
    disability_status = models.CharField(max_length=3, choices=YES_NO, null=True, blank=True)
    experience_count = models.CharField(max_length=50, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_usercommonquestions'


class UserFilesRag(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rag_files")
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_userfilesrag'
