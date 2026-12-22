from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch
from datetime import date

from core.appreciation import WORDS, NEW_YEAR_WORDS, assignment, words_for
from core.models import SeasonalAppearance, SeasonalAppreciation

class SeasonalAppreciationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="synthetic", password="test", full_name="Alex Example")
        self.setting = SeasonalAppearance.objects.create(enabled=True, theme="christmas", animation_policy="enabled")

    def test_bilingual_content_and_separate_pools(self):
        self.assertGreaterEqual(len(WORDS), 30)
        self.assertGreaterEqual(len(NEW_YEAR_WORDS), 30)
        self.assertEqual(len({word[0].casefold() for word in NEW_YEAR_WORDS}), len(NEW_YEAR_WORDS))
        self.assertTrue(all(len(word) == 4 and all(word) for word in NEW_YEAR_WORDS))

    def test_theme_assignments_remain_distinct_and_persist(self):
        christmas = assignment(self.user, "christmas", 2027)
        christmas.opened = True
        christmas.save(update_fields=["opened"])
        new_year = assignment(self.user, "new_year", 2027)
        self.assertFalse(new_year.opened)
        self.assertNotEqual(WORDS[christmas.word_index][0].casefold(), NEW_YEAR_WORDS[new_year.word_index][0].casefold())
        self.assertNotEqual(WORDS[christmas.word_index][1].casefold(), NEW_YEAR_WORDS[new_year.word_index][1].casefold())
        self.assertEqual(assignment(self.user, "new_year", 2027).pk, new_year.pk)
        christmas.refresh_from_db()
        self.assertTrue(christmas.opened)
        later = assignment(self.user, "new_year", 2028)
        self.assertNotEqual(words_for("new_year")[later.word_index][0], words_for("new_year")[new_year.word_index][0])

    def test_celebration_is_claimed_once_per_user_and_period(self):
        self.setting.theme = "new_year"
        self.setting.save(update_fields=["theme"])
        self.client.force_login(self.user)
        with patch("django.utils.timezone.localdate", return_value=date(2026,12,31)):
            first = self.client.post(reverse("claim_new_year_celebration"))
            again = self.client.post(reverse("claim_new_year_celebration"))
        self.assertEqual(first.json(), {"celebrate": True})
        self.assertEqual(again.json(), {"celebrate": False})
        self.assertTrue(SeasonalAppreciation.objects.get(user=self.user, theme="new_year", period=2027).dashboard_celebrated)

    def test_celebration_not_available_for_disabled_or_christmas(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(reverse("claim_new_year_celebration")).status_code, 404)
        self.setting.enabled = False
        self.setting.save(update_fields=["enabled"])
        self.assertEqual(self.client.post(reverse("claim_new_year_celebration")).status_code, 404)

    def test_assignment_and_opened_state_follow_user_across_sessions(self):
        from django.test import Client
        self.setting.theme = "new_year"
        self.setting.save(update_fields=["theme"])
        first, second = Client(), Client()
        first.force_login(self.user)
        second.force_login(self.user)
        a = first.get(reverse("dashboard"))
        self.assertEqual(a.status_code, 200)
        word = a.context["gift_word"]
        self.assertEqual(first.post(reverse("open_seasonal_gift")).status_code, 200)
        b = second.get(reverse("dashboard"))
        self.assertEqual(b.context["gift_word"], word)
        self.assertTrue(b.context["gift_opened"])
