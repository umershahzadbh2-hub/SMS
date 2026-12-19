from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class UserSafetyTests(TestCase):
    """Step 4: delete / deactivate rules, checked on the server."""

    def setUp(self):
        self.admin = User.objects.create_superuser("admin", password="pass12345")
        self.admin2 = User.objects.create_superuser("admin2", password="pass12345")
        self.staff = User.objects.create_user("clerk", password="pass12345")
        self.victim = User.objects.create_user("victim", password="pass12345")
        self.client.login(username="admin", password="pass12345")

    def delete(self, user):
        return self.client.post(reverse("user_delete", args=[user.pk]), follow=True)

    def toggle(self, user):
        return self.client.post(reverse("user_toggle_active", args=[user.pk]), follow=True)

    # delete
    def test_delete_works_for_plain_user(self):
        self.delete(self.victim)
        self.assertFalse(User.objects.filter(pk=self.victim.pk).exists())

    def test_delete_needs_post(self):
        resp = self.client.get(reverse("user_delete", args=[self.victim.pk]))
        self.assertEqual(resp.status_code, 200)  # confirm page only
        self.assertTrue(User.objects.filter(pk=self.victim.pk).exists())

    def test_cannot_delete_self(self):
        resp = self.delete(self.admin)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())
        self.assertContains(resp, "cannot delete your own account")

    def test_last_superuser_check_ignores_inactive_admins(self):
        from accounts.safety import is_last_active_superuser

        self.assertFalse(is_last_active_superuser(self.admin))
        self.admin2.is_active = False
        self.admin2.save()
        self.assertTrue(is_last_active_superuser(self.admin))

    def test_user_with_linked_records_is_not_deleted(self):
        LogEntry.objects.create(
            user=self.victim,
            content_type=ContentType.objects.get_for_model(User),
            object_id=str(self.staff.pk),
            object_repr="x",
            action_flag=2,
        )
        resp = self.delete(self.victim)
        self.assertTrue(User.objects.filter(pk=self.victim.pk).exists())
        self.assertContains(resp, "Deactivate the user instead")

    def test_non_superuser_cannot_delete_or_toggle(self):
        self.client.login(username="clerk", password="pass12345")
        self.delete(self.victim)
        self.toggle(self.victim)
        self.victim.refresh_from_db()
        self.assertTrue(User.objects.filter(pk=self.victim.pk).exists())
        self.assertTrue(self.victim.is_active)

    # toggle
    def test_toggle_deactivates_and_activates(self):
        self.toggle(self.victim)
        self.victim.refresh_from_db()
        self.assertFalse(self.victim.is_active)
        self.toggle(self.victim)
        self.victim.refresh_from_db()
        self.assertTrue(self.victim.is_active)

    def test_toggle_needs_post(self):
        resp = self.client.get(reverse("user_toggle_active", args=[self.victim.pk]))
        self.assertEqual(resp.status_code, 405)

    def test_cannot_deactivate_self(self):
        resp = self.toggle(self.admin)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertContains(resp, "cannot deactivate your own account")

    def test_can_deactivate_other_superuser_while_another_stays_active(self):
        self.toggle(self.admin2)
        self.admin2.refresh_from_db()
        self.assertFalse(self.admin2.is_active)

    def test_deactivated_user_cannot_log_in(self):
        self.toggle(self.victim)
        self.client.logout()
        self.assertFalse(self.client.login(username="victim", password="pass12345"))


class GroupPageTests(TestCase):
    """Step 5: Groups (roles) list, form with the permissions table, delete."""

    def setUp(self):
        from django.contrib.auth.models import Group, Permission

        self.Group, self.Permission = Group, Permission
        self.admin = User.objects.create_superuser("admin", password="pass12345")
        self.staff = User.objects.create_user("clerk", password="pass12345")
        self.client.login(username="admin", password="pass12345")

    def perm(self, app, codename):
        return self.Permission.objects.get(content_type__app_label=app, codename=codename)

    def test_pages_are_superuser_only(self):
        group = self.Group.objects.create(name="G")
        urls = [
            reverse("group_list"),
            reverse("group_create"),
            reverse("group_edit", args=[group.pk]),
            reverse("group_delete", args=[group.pk]),
        ]
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302)  # to login
        self.client.login(username="clerk", password="pass12345")
        for url in urls:
            resp = self.client.get(url)
            self.assertRedirects(resp, reverse("dashboard"), fetch_redirect_response=False)
        self.client.post(urls[3])
        self.assertTrue(self.Group.objects.filter(pk=group.pk).exists())

    def test_create_group_saves_ticked_permissions(self):
        view_fee = self.perm("fees", "view_studentfee")
        add_pay = self.perm("fees", "add_payment")
        resp = self.client.post(
            reverse("group_create"),
            {"name": "Accountant", "permissions": [view_fee.pk, add_pay.pk]},
        )
        self.assertRedirects(resp, reverse("group_list"))
        group = self.Group.objects.get(name="Accountant")
        self.assertEqual(set(group.permissions.all()), {view_fee, add_pay})

    def test_edit_page_shows_saved_ticks_and_can_remove(self):
        view_fee = self.perm("fees", "view_studentfee")
        add_pay = self.perm("fees", "add_payment")
        group = self.Group.objects.create(name="Accountant")
        group.permissions.set([view_fee, add_pay])
        resp = self.client.get(reverse("group_edit", args=[group.pk]))
        self.assertContains(resp, f'value="{view_fee.pk}" id="perm_{view_fee.pk}" aria-label="{view_fee.name}" checked')
        self.assertNotContains(resp, f'value="{self.perm("fees", "delete_payment").pk}" id="perm_{self.perm("fees", "delete_payment").pk}" aria-label="Can delete payment" checked')
        self.client.post(reverse("group_edit", args=[group.pk]), {"name": "Accountant", "permissions": [view_fee.pk]})
        self.assertEqual(set(group.permissions.all()), {view_fee})

    def test_hidden_app_permissions_cannot_be_sent(self):
        hidden = self.Permission.objects.get(content_type__app_label="auth", codename="add_user")
        resp = self.client.post(reverse("group_create"), {"name": "Sneaky", "permissions": [hidden.pk]})
        self.assertEqual(resp.status_code, 200)  # form error, nothing saved
        self.assertFalse(self.Group.objects.filter(name="Sneaky").exists())

    def test_hidden_app_permissions_are_kept_on_save(self):
        hidden = self.Permission.objects.get(content_type__app_label="auth", codename="add_user")
        group = self.Group.objects.create(name="Mixed")
        group.permissions.add(hidden)
        view_fee = self.perm("fees", "view_studentfee")
        self.client.post(reverse("group_edit", args=[group.pk]), {"name": "Mixed", "permissions": [view_fee.pk]})
        self.assertEqual(set(group.permissions.all()), {hidden, view_fee})

    def test_table_shows_only_allowed_apps(self):
        resp = self.client.get(reverse("group_create"))
        labels = [app["label"] for app in resp.context["form"].matrix]
        self.assertEqual(labels, ["students", "academics", "fees", "exams", "core"])

    def test_duplicate_name_is_rejected_even_with_other_case(self):
        self.Group.objects.create(name="Teacher")
        resp = self.client.post(reverse("group_create"), {"name": "teacher"})
        self.assertContains(resp, "already exists")
        self.assertEqual(self.Group.objects.count(), 1)

    def test_list_shows_user_and_permission_counts(self):
        group = self.Group.objects.create(name="Clerk")
        group.permissions.set([self.perm("students", "view_student"), self.perm("students", "add_student")])
        self.staff.groups.add(group)
        resp = self.client.get(reverse("group_list"))
        row = resp.context["groups"][0]
        self.assertEqual((row.user_count, row.perm_count), (1, 2))

    def test_delete_page_warns_about_users_and_deletes_only_on_post(self):
        group = self.Group.objects.create(name="Clerk")
        self.staff.groups.add(group)
        resp = self.client.get(reverse("group_delete", args=[group.pk]))
        self.assertContains(resp, "1 user")
        self.assertTrue(self.Group.objects.filter(pk=group.pk).exists())
        self.client.post(reverse("group_delete", args=[group.pk]))
        self.assertFalse(self.Group.objects.filter(pk=group.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.staff.pk).exists())  # user is kept
