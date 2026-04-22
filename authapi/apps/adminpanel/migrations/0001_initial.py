from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('authapp', '0033_stripewebhookevent_adminuser_stripecustomer_and_more'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='AdminUser',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('role', models.CharField(choices=[('super_admin', 'Super Admin'), ('admin', 'Admin'), ('moderator', 'Moderator')], default='admin', max_length=50)),
                        ('is_active', models.BooleanField(default=True)),
                        ('last_login_at', models.DateTimeField(blank=True, null=True)),
                        ('last_ip_address', models.CharField(blank=True, max_length=45, null=True)),
                        ('notes', models.TextField(blank=True, null=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='admin_profile', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'db_table': 'authapp_adminuser', 'ordering': ['-created_at']},
                ),
                migrations.CreateModel(
                    name='AdminAuditLog',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('action', models.CharField(choices=[('login', 'Admin Login'), ('logout', 'Admin Logout'), ('user_create', 'User Created'), ('user_update', 'User Updated'), ('user_delete', 'User Deleted'), ('plan_create', 'Plan Created'), ('plan_update', 'Plan Updated'), ('plan_delete', 'Plan Deleted'), ('subscription_update', 'Subscription Updated'), ('subscription_cancel', 'Subscription Cancelled'), ('settings_update', 'Settings Updated'), ('other', 'Other')], max_length=50)),
                        ('resource_type', models.CharField(blank=True, max_length=100, null=True)),
                        ('resource_id', models.IntegerField(blank=True, null=True)),
                        ('description', models.TextField()),
                        ('changes', models.JSONField(blank=True, null=True)),
                        ('ip_address', models.CharField(blank=True, max_length=45, null=True)),
                        ('user_agent', models.TextField(blank=True, null=True)),
                        ('status', models.CharField(choices=[('success', 'Success'), ('failure', 'Failure'), ('warning', 'Warning')], default='success', max_length=20)),
                        ('error_message', models.TextField(blank=True, null=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('admin_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_logs', to='adminpanel.adminuser')),
                    ],
                    options={'db_table': 'authapp_adminauditlog', 'ordering': ['-created_at']},
                ),
            ],
            database_operations=[],
        ),
    ]
