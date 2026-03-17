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
                    name='UserJobs',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('job_title', models.CharField(max_length=255)),
                        ('company_name', models.CharField(max_length=255)),
                        ('company_url', models.CharField(max_length=255)),
                        ('location', models.CharField(max_length=255)),
                        ('job_url', models.CharField(max_length=255)),
                        ('work_type', models.CharField(max_length=255)),
                        ('posted_at', models.CharField(max_length=255)),
                        ('salary', models.CharField(max_length=255)),
                        ('description', models.TextField()),
                        ('status', models.CharField(choices=[('not applied', 'Not Applied'), ('in_progress', 'In Progress'), ('applied', 'Applied'), ('direct apply', 'Direct Apply'), ('retry scheduled', 'Retry Scheduled')], default='not applied', max_length=20)),
                        ('apply_url', models.CharField(max_length=255)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('is_easy_apply', models.BooleanField()),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userjobs'},
                ),
                migrations.CreateModel(
                    name='AdditionalData',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('data_and_label', models.JSONField()),
                        ('user_id', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                        ('job', models.ForeignKey(default=None, on_delete=django.db.models.deletion.CASCADE, to='jobs.userjobs')),
                    ],
                    options={'db_table': 'authapp_additionaldata'},
                ),
                migrations.CreateModel(
                    name='UserApplyTurn',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('remaining_turns', models.IntegerField(default=2)),
                        ('last_reset', models.DateTimeField(auto_now_add=True)),
                        ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='apply_turn', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userapplyturn'},
                ),
            ],
            database_operations=[],
        ),
    ]
