"""
Tests for apps/profiles/models.py
Covers: UserFiles, UserPreferences, UserDetails, UserExperience,
        UserProjects, UserEducation, UserCertifications,
        UserCommonQuestions, UserFilesRag
"""
from django.test import TestCase
from django.contrib.auth.models import User

from apps.profiles.models import (
    UserFiles,
    UserPreferences,
    UserDetails,
    UserExperience,
    UserProjects,
    UserEducation,
    UserCertifications,
    UserCommonQuestions,
    UserFilesRag,
    LocationFilterChoices,
)


def make_user(username="profileuser", email="profile@example.com"):
    return User.objects.create_user(username=username, email=email, password="pass")


# ──────────────────────────────────────────────
# UserFiles
# ──────────────────────────────────────────────

class UserFilesModelTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_create_user_file(self):
        uf = UserFiles.objects.create(
            user_id=self.user,
            resumePath="/media/resume.pdf",
            resumeName="My Resume",
        )
        self.assertIsNotNone(uf.pk)
        self.assertEqual(uf.resumeName, "My Resume")

    def test_db_table_name(self):
        self.assertEqual(UserFiles._meta.db_table, "authapp_userfiles")

    def test_multiple_files_per_user(self):
        UserFiles.objects.create(user_id=self.user, resumePath="/a.pdf", resumeName="A")
        UserFiles.objects.create(user_id=self.user, resumePath="/b.pdf", resumeName="B")
        self.assertEqual(UserFiles.objects.filter(user_id=self.user).count(), 2)


# ──────────────────────────────────────────────
# UserPreferences
# ──────────────────────────────────────────────

class UserPreferencesModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="prefuser", email="pref@example.com")

    def test_create_preferences(self):
        pref = UserPreferences.objects.create(
            user_id=self.user,
            job_locations=["Remote", "New York"],
            job_titles=["Engineer", "Developer"],
        )
        self.assertEqual(pref.location_filter, LocationFilterChoices.SELECTED)

    def test_default_location_filter_is_selected(self):
        pref = UserPreferences.objects.create(
            user_id=self.user, job_locations=[], job_titles=[]
        )
        self.assertEqual(pref.location_filter, LocationFilterChoices.SELECTED)

    def test_location_filter_all(self):
        pref = UserPreferences.objects.create(
            user_id=self.user,
            job_locations=[],
            job_titles=[],
            location_filter=LocationFilterChoices.ALL,
        )
        self.assertEqual(pref.location_filter, "all")

    def test_db_table_name(self):
        self.assertEqual(UserPreferences._meta.db_table, "authapp_userpreferences")

    def test_one_to_one_constraint(self):
        from django.db import IntegrityError
        UserPreferences.objects.create(
            user_id=self.user, job_locations=[], job_titles=[]
        )
        with self.assertRaises(IntegrityError):
            UserPreferences.objects.create(
                user_id=self.user, job_locations=[], job_titles=[]
            )


# ──────────────────────────────────────────────
# UserDetails
# ──────────────────────────────────────────────

class UserDetailsModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="detailuser", email="detail@example.com")

    def test_create_user_details(self):
        ud = UserDetails.objects.create(
            user_id=self.user,
            country_code="+1",
            mobile_number="555-0100",
            location="New York",
        )
        self.assertIsNotNone(ud.pk)

    def test_optional_fields_nullable(self):
        ud = UserDetails.objects.create(
            user_id=self.user,
            country_code="+1",
            mobile_number="555-0100",
            location="NY",
        )
        self.assertIsNone(ud.first_name)
        self.assertIsNone(ud.last_name)
        self.assertIsNone(ud.position)

    def test_db_table_name(self):
        self.assertEqual(UserDetails._meta.db_table, "authapp_userdetails")


# ──────────────────────────────────────────────
# UserExperience
# ──────────────────────────────────────────────

class UserExperienceModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="expuser", email="exp@example.com")

    def test_create_experience(self):
        exp = UserExperience.objects.create(
            user_id=self.user,
            title="Software Engineer",
            company="Acme",
        )
        self.assertEqual(exp.title, "Software Engineer")

    def test_description_optional(self):
        exp = UserExperience.objects.create(
            user_id=self.user, title="Dev", company="Corp"
        )
        self.assertIsNone(exp.description)

    def test_db_table_name(self):
        self.assertEqual(UserExperience._meta.db_table, "authapp_userexperience")


# ──────────────────────────────────────────────
# UserProjects
# ──────────────────────────────────────────────

class UserProjectsModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="projuser", email="proj@example.com")

    def test_create_project(self):
        proj = UserProjects.objects.create(
            user_id=self.user,
            name="My Portfolio",
        )
        self.assertEqual(proj.name, "My Portfolio")
        self.assertIsNone(proj.link)

    def test_db_table_name(self):
        self.assertEqual(UserProjects._meta.db_table, "authapp_userprojects")


# ──────────────────────────────────────────────
# UserEducation
# ──────────────────────────────────────────────

class UserEducationModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="eduuser", email="edu@example.com")

    def test_create_education(self):
        edu = UserEducation.objects.create(
            user_id=self.user,
            institute="MIT",
            major="Computer Science",
        )
        self.assertEqual(edu.institute, "MIT")

    def test_grade_optional(self):
        edu = UserEducation.objects.create(
            user_id=self.user, institute="MIT", major="CS"
        )
        self.assertIsNone(edu.grade)

    def test_db_table_name(self):
        self.assertEqual(UserEducation._meta.db_table, "authapp_usereducation")


# ──────────────────────────────────────────────
# UserCertifications
# ──────────────────────────────────────────────

class UserCertificationsModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="certuser", email="cert@example.com")

    def test_create_certification(self):
        cert = UserCertifications.objects.create(
            user_id=self.user,
            ceritification_name="AWS Solutions Architect",
            certification_link="https://aws.amazon.com/cert",
        )
        self.assertIsNotNone(cert.pk)

    def test_db_table_name(self):
        self.assertEqual(UserCertifications._meta.db_table, "authapp_usercertifications")


# ──────────────────────────────────────────────
# UserCommonQuestions
# ──────────────────────────────────────────────

class UserCommonQuestionsModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="cquser", email="cq@example.com")

    def test_create_common_questions(self):
        cq = UserCommonQuestions.objects.create(user=self.user)
        self.assertEqual(cq.answer_mode, "ai")

    def test_one_to_one_constraint(self):
        from django.db import IntegrityError
        UserCommonQuestions.objects.create(user=self.user)
        with self.assertRaises(IntegrityError):
            UserCommonQuestions.objects.create(user=self.user)

    def test_reverse_relation(self):
        UserCommonQuestions.objects.create(user=self.user)
        self.assertIsNotNone(self.user.common_questions)

    def test_db_table_name(self):
        self.assertEqual(UserCommonQuestions._meta.db_table, "authapp_usercommonquestions")


# ──────────────────────────────────────────────
# UserFilesRag
# ──────────────────────────────────────────────

class UserFilesRagModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="raguser", email="rag@example.com")

    def test_create_rag_file(self):
        rag = UserFilesRag.objects.create(
            user=self.user,
            file_name="knowledge.pdf",
            file_path="/media/rag/knowledge.pdf",
        )
        self.assertEqual(rag.file_name, "knowledge.pdf")

    def test_multiple_rag_files_per_user(self):
        UserFilesRag.objects.create(user=self.user, file_name="a.pdf", file_path="/a")
        UserFilesRag.objects.create(user=self.user, file_name="b.pdf", file_path="/b")
        self.assertEqual(self.user.rag_files.count(), 2)

    def test_db_table_name(self):
        self.assertEqual(UserFilesRag._meta.db_table, "authapp_userfilesrag")
