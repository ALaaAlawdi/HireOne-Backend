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
                    name='UserReports',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('reporting_frequency', models.CharField(choices=[('daily', 'Daily'), ('weekly', 'Weekly'), ('monthly', 'Monthly')], default='weekly', max_length=255)),
                        ('report_type', models.CharField(choices=[('short', 'Short'), ('full', 'Full')], default='short', max_length=10)),
                        ('last_report', models.TextField(blank=True, default=None, null=True)),
                        ('delivered_on', models.DateTimeField(blank=True, default=None, null=True)),
                        ('is_pending', models.BooleanField(default=True)),
                        ('user_id', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_userreports'},
                ),
            ],
            database_operations=[],
        ),
    ]
