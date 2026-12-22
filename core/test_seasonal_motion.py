from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.db import DatabaseError
from django.test import RequestFactory, SimpleTestCase

from core.admin import SeasonalAppearanceAdmin
from core.context_processors import seasonal_appearance
from core.models import SeasonalAppearance


class SeasonalMotionConfigurationTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/")

    def render_setting(self, policy):
        row = {"enabled": True, "theme": "christmas", "animation_policy": policy}
        with patch.object(SeasonalAppearance.objects, "filter") as query:
            query.return_value.values.return_value.first.return_value = row
            result = seasonal_appearance(self.request)
            self.assertEqual(seasonal_appearance(self.request), result)
            query.assert_called_once()
        return result

    def test_valid_policies_are_exposed_and_query_is_cached_per_request(self):
        for policy in ("enabled", "system", "disabled"):
            with self.subTest(policy=policy):
                self.request = RequestFactory().get("/")
                self.assertEqual(self.render_setting(policy)["seasonal_animation_policy"], policy)

    def test_invalid_policy_fails_to_static(self):
        self.assertEqual(self.render_setting("unknown")["seasonal_animation_policy"], "disabled")

    def test_unavailable_configuration_falls_back_to_standard_appearance(self):
        with patch.object(SeasonalAppearance.objects, "filter", side_effect=DatabaseError):
            self.assertEqual(seasonal_appearance(self.request), {})

    def test_policy_default_enables_seasonal_motion(self):
        self.assertEqual(SeasonalAppearance().animation_policy, "enabled")

    def test_only_superusers_can_change_configuration(self):
        admin = SeasonalAppearanceAdmin(SeasonalAppearance, AdminSite())
        self.request.user = SimpleNamespace(is_active=True, is_superuser=False)
        self.assertFalse(admin.has_change_permission(self.request))
        self.assertFalse(admin.has_view_permission(self.request))
        self.request.user.is_superuser = True
        self.assertTrue(admin.has_change_permission(self.request))
        self.assertTrue(admin.has_view_permission(self.request))
