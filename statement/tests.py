from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from .models import DecisionTree, Statement


class StatementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("decision", password="StrongPass123!")
        self.profile = UserProfile.objects.create(
            user=self.user,
            special_privilege_password="secret",
        )
        self.client.force_login(self.user)
        self.client.session["private_access"] = True
        self.client.session.save()
        self.tree = DecisionTree.objects.create(name="Career", description="Choices")

    def test_decision_tree_list_requires_private_access(self):
        self.client.session["private_access"] = False
        self.client.session.save()
        response = self.client.get(reverse("statements:decision_tree_list"))
        self.assertRedirects(
            response,
            reverse("private_access", args=["statements:decision_tree_list"]),
            fetch_redirect_response=False,
        )

    def test_decision_tree_and_statement_string_representations(self):
        self.assertEqual(str(self.tree), "Career")
        root = Statement.objects.create(
            tree=self.tree,
            title="Root",
            status=Statement.Status.OPEN,
        )
        child = Statement.objects.create(
            tree=self.tree,
            parent=root,
            title="Child",
            status=Statement.Status.OPEN,
        )
        self.assertEqual(str(root), "Root")
        self.assertIsNone(root.parent)
        self.assertEqual(child.parent, root)
        self.assertEqual(list(root.children.all()), [child])
