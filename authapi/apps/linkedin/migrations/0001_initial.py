from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='UserLinkedInAccountCredentials',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('linkedin_email', models.CharField(max_length=255)),
                        ('linkedin_password', models.CharField(max_length=255)),
                        ('is_authorized', models.BooleanField(default=False)),
                        ('user_id', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userlinkedinaccountcredentials'},
                ),
                migrations.CreateModel(
                    name='SteelProfile',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('profile_id', models.CharField(max_length=200)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='steel_profiles', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_steelprofile', 'ordering': ['-created_at']},
                ),
                migrations.CreateModel(
                    name='UserScraperLogs',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('scraper_logs', models.JSONField(blank=True, default=None, null=True)),
                        ('number_of_retries', models.IntegerField()),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(blank=True, default=None, null=True)),
                        ('user_linkedin_account', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='linkedin.userlinkedinaccountcredentials')),
                    ],
                    options={'db_table': 'authapp_userscraperlogs'},
                ),
            ],
            database_operations=[],
        ),
    ]
