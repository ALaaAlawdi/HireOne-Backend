"""
Tests for apps/adminpanel/models.py and permissions
Covers: AdminUser, AdminAuditLog, AdminRole, has_permission()
"""
from django.contrib.auth.models import User
from django.test import TestCase, RequestFactory

from apps.adminpanel.models import AdminUser, AdminAuditLog, AdminRole


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="adminuser", email="admin@example.com", is_staff=False):
    return User.objects.create_user(
        username=username, email=email, password="pass", is_staff=is_staff
    )


def make_admin(user, role=AdminRole.ADMIN):
    return AdminUser.objects.create(user=user, role=role)


# ──────────────────────────────────────────────
# AdminUser model
# ──────────────────────────────────────────────

class AdminUserModelTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_create_admin_user(self):
        admin = make_admin(self.user)
        self.assertEqual(admin.role, AdminRole.ADMIN)
        self.assertTrue(admin.is_active)

    def test_str_representation(self):
        admin = make_admin(self.user)
        s = str(admin)
        self.assertIn(self.user.email, s)
        self.assertIn(AdminRole.ADMIN, s)

    def test_default_role_is_admin(self):
        admin = AdminUser.objects.create(user=self.user)
        self.assertEqual(admin.role, AdminRole.ADMIN)

    def test_one_to_one_constraint(self):
        from django.db import IntegrityError
        make_admin(self.user)
        with self.assertRaises(IntegrityError):
            make_admin(self.user, role=AdminRole.MODERATOR)

    def test_reverse_relation_admin_profile(self):
        make_admin(self.user)
        self.assertIsNotNone(self.user.admin_profile)

    def test_db_table_name(self):
        self.assertEqual(AdminUser._meta.db_table, "authapp_adminuser")


# ──────────────────────────────────────────────
# AdminUser.has_permission()
# ──────────────────────────────────────────────

class AdminUserPermissionTests(TestCase):
    def setUp(self):
        self.super_user = make_user(username="super", email="super@example.com")
        self.admin_user = make_user(username="admin", email="admin2@example.com")
        self.mod_user = make_user(username="mod", email="mod@example.com")

        self.super_admin = make_admin(self.super_user, role=AdminRole.SUPER_ADMIN)
        self.admin = make_admin(self.admin_user, role=AdminRole.ADMIN)
        self.moderator = make_admin(self.mod_user, role=AdminRole.MODERATOR)

    def test_super_admin_has_all_permissions(self):
        for perm in ["manage_users", "manage_plans", "view_stats", "delete_anything"]:
            self.assertTrue(self.super_admin.has_permission(perm))

    def test_admin_has_manage_users(self):
        self.assertTrue(self.admin.has_permission("manage_users"))

    def test_admin_has_manage_plans(self):
        self.assertTrue(self.admin.has_permission("manage_plans"))

    def test_admin_has_view_stats(self):
        self.assertTrue(self.admin.has_permission("view_stats"))

    def test_admin_has_view_reports(self):
        self.assertTrue(self.admin.has_permission("view_reports"))

    def test_admin_has_manage_subscriptions(self):
        self.assertTrue(self.admin.has_permission("manage_subscriptions"))

    def test_admin_lacks_unknown_permission(self):
        self.assertFalse(self.admin.has_permission("delete_everything"))

    def test_moderator_has_view_stats(self):
        self.assertTrue(self.moderator.has_permission("view_stats"))

    def test_moderator_has_view_reports(self):
        self.assertTrue(self.moderator.has_permission("view_reports"))

    def test_moderator_lacks_manage_users(self):
        self.assertFalse(self.moderator.has_permission("manage_users"))

    def test_moderator_lacks_manage_plans(self):
        self.assertFalse(self.moderator.has_permission("manage_plans"))


# ──────────────────────────────────────────────
# AdminRole choices
# ──────────────────────────────────────────────

class AdminRoleChoicesTests(TestCase):
    def test_role_values(self):
        self.assertEqual(AdminRole.SUPER_ADMIN, "super_admin")
        self.assertEqual(AdminRole.ADMIN, "admin")
        self.assertEqual(AdminRole.MODERATOR, "moderator")

    def test_role_labels(self):
        labels = dict(AdminRole.choices)
        self.assertEqual(labels["super_admin"], "Super Admin")
        self.assertEqual(labels["admin"], "Admin")
        self.assertEqual(labels["moderator"], "Moderator")


# ──────────────────────────────────────────────
# AdminAuditLog model
# ──────────────────────────────────────────────

class AdminAuditLogModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="audituser", email="audit@example.com")
        self.admin = make_admin(self.user)

    def test_create_audit_log(self):
        log = AdminAuditLog.objects.create(
            admin_user=self.admin,
            action="login",
            description="Admin logged in",
        )
        self.assertEqual(log.action, "login")
        self.assertEqual(log.status, "success")

    def test_str_representation(self):
        log = AdminAuditLog.objects.create(
            admin_user=self.admin,
            action="user_create",
            description="Created a user",
        )
        self.assertIn("user_create", str(log))

    def test_admin_user_nullable_on_delete(self):
        log = AdminAuditLog.objects.create(
            admin_user=self.admin,
            action="logout",
            description="Logged out",
        )
        # Deleting the admin should set admin_user to NULL (SET_NULL)
        self.admin.delete()
        log.refresh_from_db()
        self.assertIsNone(log.admin_user)

    def test_reverse_relation_audit_logs(self):
        AdminAuditLog.objects.create(
            admin_user=self.admin, action="login", description="Login"
        )
        AdminAuditLog.objects.create(
            admin_user=self.admin, action="logout", description="Logout"
        )
        self.assertEqual(self.admin.audit_logs.count(), 2)

    def test_changes_json_field(self):
        changes = {"before": {"is_active": True}, "after": {"is_active": False}}
        log = AdminAuditLog.objects.create(
            admin_user=self.admin,
            action="user_update",
            description="Deactivated user",
            changes=changes,
        )
        log.refresh_from_db()
        self.assertEqual(log.changes["before"]["is_active"], True)

    def test_failure_status(self):
        log = AdminAuditLog.objects.create(
            admin_user=self.admin,
            action="login",
            description="Failed login",
            status="failure",
            error_message="Invalid credentials",
        )
        self.assertEqual(log.status, "failure")
        self.assertEqual(log.error_message, "Invalid credentials")

    def test_db_table_name(self):
        self.assertEqual(AdminAuditLog._meta.db_table, "authapp_adminauditlog")

    def test_ordering_most_recent_first(self):
        log1 = AdminAuditLog.objects.create(
            admin_user=self.admin, action="login", description="First"
        )
        log2 = AdminAuditLog.objects.create(
            admin_user=self.admin, action="logout", description="Second"
        )
        logs = list(AdminAuditLog.objects.filter(admin_user=self.admin))
        self.assertEqual(logs[0].id, log2.id)  # most recent first
