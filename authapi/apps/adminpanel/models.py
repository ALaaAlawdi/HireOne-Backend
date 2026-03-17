from django.db import models
from django.contrib.auth.models import User


class AdminRole(models.TextChoices):
    """Admin role levels"""
    SUPER_ADMIN = "super_admin", "Super Admin"
    ADMIN = "admin", "Admin"
    MODERATOR = "moderator", "Moderator"


class AdminUser(models.Model):
    """Extended admin information for users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="admin_profile")
    role = models.CharField(max_length=50, choices=AdminRole.choices, default=AdminRole.ADMIN)
    is_active = models.BooleanField(default=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    last_ip_address = models.CharField(max_length=45, null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'authapp_adminuser'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.email} ({self.role})"

    def has_permission(self, permission: str) -> bool:
        """Check if admin has specific permission"""
        if self.role == AdminRole.SUPER_ADMIN:
            return True
        admin_permissions = {
            AdminRole.ADMIN: [
                'manage_users',
                'manage_plans',
                'view_stats',
                'view_reports',
                'manage_subscriptions',
            ],
            AdminRole.MODERATOR: [
                'view_stats',
                'view_reports',
            ],
        }
        return permission in admin_permissions.get(self.role, [])


class AdminAuditLog(models.Model):
    """Audit trail for all admin actions"""
    ACTION_CHOICES = (
        ('login', 'Admin Login'),
        ('logout', 'Admin Logout'),
        ('user_create', 'User Created'),
        ('user_update', 'User Updated'),
        ('user_delete', 'User Deleted'),
        ('plan_create', 'Plan Created'),
        ('plan_update', 'Plan Updated'),
        ('plan_delete', 'Plan Deleted'),
        ('subscription_update', 'Subscription Updated'),
        ('subscription_cancel', 'Subscription Cancelled'),
        ('settings_update', 'Settings Updated'),
        ('other', 'Other'),
    )

    admin_user = models.ForeignKey(
        AdminUser, on_delete=models.SET_NULL, null=True, related_name="audit_logs"
    )
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    resource_type = models.CharField(max_length=100, null=True, blank=True)
    resource_id = models.IntegerField(null=True, blank=True)
    description = models.TextField()
    changes = models.JSONField(null=True, blank=True)
    ip_address = models.CharField(max_length=45, null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        default='success',
        choices=[('success', 'Success'), ('failure', 'Failure'), ('warning', 'Warning')],
    )
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_adminauditlog'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['admin_user', '-created_at']),
            models.Index(fields=['action', '-created_at']),
            models.Index(fields=['resource_type', 'resource_id']),
        ]

    def __str__(self):
        return f"{self.admin_user} - {self.action} ({self.created_at})"
