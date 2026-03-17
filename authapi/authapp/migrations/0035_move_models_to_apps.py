"""
State-only migration: removes all models from authapp's migration state.
They now live in their respective domain apps (accounts, profiles, linkedin,
jobs, reports, subscriptions, payments, adminpanel).

The database tables are NOT touched — all models use db_table = 'authapp_...'
so no rename or data migration is needed.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('authapp', '0034_alter_userjobs_status'),
        ('accounts', '0001_initial'),
        ('profiles', '0001_initial'),
        ('linkedin', '0001_initial'),
        ('jobs', '0001_initial'),
        ('reports', '0001_initial'),
        ('subscriptions', '0001_initial'),
        ('payments', '0001_initial'),
        ('adminpanel', '0001_initial'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.DeleteModel('GoogleAccount'),
                migrations.DeleteModel('UserDetails'),
                migrations.DeleteModel('UserPreferences'),
                migrations.DeleteModel('UserFiles'),
                migrations.DeleteModel('UserFilesRag'),
                migrations.DeleteModel('UserExperience'),
                migrations.DeleteModel('UserProjects'),
                migrations.DeleteModel('UserEducation'),
                migrations.DeleteModel('UserCertifications'),
                migrations.DeleteModel('UserCommonQuestions'),
                migrations.DeleteModel('UserLinkedInAccountCredentials'),
                migrations.DeleteModel('SteelProfile'),
                migrations.DeleteModel('UserScraperLogs'),
                migrations.DeleteModel('UserJobs'),
                migrations.DeleteModel('AdditionalData'),
                migrations.DeleteModel('UserApplyTurn'),
                migrations.DeleteModel('UserReports'),
                migrations.DeleteModel('Plans'),
                migrations.DeleteModel('UserPlans'),
                migrations.DeleteModel('StripeCustomer'),
                migrations.DeleteModel('StripePlan'),
                migrations.DeleteModel('StripePaymentIntent'),
                migrations.DeleteModel('StripeWebhookEvent'),
                migrations.DeleteModel('AdminUser'),
                migrations.DeleteModel('AdminAuditLog'),
            ],
            database_operations=[],  # Don't touch the DB
        ),
    ]
