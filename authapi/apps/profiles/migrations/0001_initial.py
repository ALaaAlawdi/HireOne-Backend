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
                    name='UserFiles',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('resumePath', models.CharField(max_length=255)),
                        ('resumeName', models.CharField(max_length=255)),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userfiles'},
                ),
                migrations.CreateModel(
                    name='UserPreferences',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('job_locations', models.JSONField()),
                        ('job_titles', models.JSONField()),
                        ('headline', models.TextField(blank=True, null=True)),
                        ('cover_letter', models.TextField(blank=True, null=True)),
                        ('summary', models.TextField(blank=True, null=True)),
                        ('location_filter', models.CharField(choices=[('all', 'All Locations'), ('selected', 'Selected Locations')], default='selected', max_length=20)),
                        ('user_id', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userpreferences'},
                ),
                migrations.CreateModel(
                    name='UserDetails',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('first_name', models.CharField(blank=True, max_length=255, null=True)),
                        ('last_name', models.CharField(blank=True, max_length=255, null=True)),
                        ('position', models.CharField(blank=True, max_length=255, null=True)),
                        ('country_code', models.CharField(max_length=255)),
                        ('mobile_number', models.CharField(max_length=255)),
                        ('location', models.CharField(max_length=255)),
                        ('nationality', models.CharField(blank=True, max_length=255, null=True)),
                        ('english_proficiency', models.CharField(blank=True, max_length=255, null=True)),
                        ('arabic_proficiency', models.CharField(blank=True, max_length=255, null=True)),
                        ('user_skills', models.JSONField(blank=True, null=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userdetails'},
                ),
                migrations.CreateModel(
                    name='UserExperience',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('title', models.CharField(max_length=255)),
                        ('company', models.CharField(max_length=255)),
                        ('description', models.TextField(blank=True, null=True)),
                        ('start_date', models.DateField(blank=True, null=True)),
                        ('end_date', models.DateField(blank=True, null=True)),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userexperience'},
                ),
                migrations.CreateModel(
                    name='UserProjects',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('name', models.CharField(max_length=500)),
                        ('description', models.CharField(blank=True, max_length=1000, null=True)),
                        ('link', models.CharField(blank=True, max_length=500, null=True)),
                        ('start_date', models.CharField(blank=True, max_length=255, null=True)),
                        ('end_date', models.CharField(blank=True, max_length=255, null=True)),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userprojects'},
                ),
                migrations.CreateModel(
                    name='UserEducation',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('institute', models.CharField(max_length=255)),
                        ('major', models.CharField(max_length=255)),
                        ('start_date', models.CharField(blank=True, max_length=255, null=True)),
                        ('end_date', models.CharField(blank=True, max_length=255, null=True)),
                        ('grade', models.CharField(blank=True, max_length=255, null=True)),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_usereducation'},
                ),
                migrations.CreateModel(
                    name='UserCertifications',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('ceritification_name', models.CharField(max_length=255)),
                        ('certification_link', models.CharField(max_length=255)),
                        ('description', models.TextField(blank=True, null=True)),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_usercertifications'},
                ),
                migrations.CreateModel(
                    name='UserCommonQuestions',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('answer_mode', models.CharField(choices=[('ai', 'AI'), ('semi', 'Semi')], default='ai', max_length=10)),
                        ('relocate', models.CharField(blank=True, choices=[('yes', 'Yes'), ('no', 'No'), ('depends', 'Depends')], max_length=10, null=True)),
                        ('start_date', models.DateField(blank=True, null=True)),
                        ('current_salary', models.CharField(blank=True, max_length=50, null=True)),
                        ('expected_salary', models.CharField(blank=True, max_length=50, null=True)),
                        ('bachelor_completed', models.CharField(blank=True, choices=[('yes', 'Yes'), ('no', 'No')], max_length=3, null=True)),
                        ('english_level', models.CharField(blank=True, max_length=20, null=True)),
                        ('disability_status', models.CharField(blank=True, choices=[('yes', 'Yes'), ('no', 'No')], max_length=3, null=True)),
                        ('experience_count', models.CharField(blank=True, max_length=50, null=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='common_questions', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_usercommonquestions'},
                ),
                migrations.CreateModel(
                    name='UserFilesRag',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('file_name', models.CharField(max_length=255)),
                        ('file_path', models.CharField(max_length=500)),
                        ('uploaded_at', models.DateTimeField(auto_now_add=True)),
                        ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='rag_files', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userfilesrag'},
                ),
            ],
            database_operations=[],
        ),
    ]
