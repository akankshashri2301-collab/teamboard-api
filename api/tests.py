from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from rest_framework.test import APITestCase

from .models import Company, KBEntry, QueryLog

REGISTER = '/api/auth/register/'
LOGIN = '/api/auth/login/'
QUERY = '/api/kb/query/'
SUMMARY = '/api/admin/usage-summary/'

ACME = {
    'username': 'acmecorp',
    'password': 'securepass123',
    'company_name': 'Acme Corp',
    'email': 'dev@acmecorp.com',
}


class BaseTest(APITestCase):
    def register(self, **overrides):
        return self.client.post(REGISTER, {**ACME, **overrides}, format='json')

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def search(self, term):
        return self.client.post(QUERY, {'search': term}, format='json')


class AuthTests(BaseTest):
    def test_register(self):
        res = self.register()
        self.assertEqual(res.status_code, 201)
        self.assertEqual(set(res.data), {'username', 'company_name', 'api_key', 'access'})
        company = Company.objects.get(user__username='acmecorp')
        self.assertEqual(company.company_name, 'Acme Corp')
        self.assertEqual(company.api_key, res.data['api_key'])
        self.assertTrue(company.api_key)

    def test_register_ignores_role(self):
        self.assertEqual(self.register(role='admin').status_code, 201)
        self.assertEqual(Company.objects.get().role, Company.Role.CLIENT)

    def test_register_duplicate_username(self):
        self.register()
        self.assertEqual(self.register().status_code, 400)
        self.assertEqual(User.objects.count(), 1)

    def test_register_missing_fields(self):
        res = self.client.post(REGISTER, {'username': 'x'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_public_endpoints_ignore_a_bad_token(self):
        self.auth('not-a-real-token')
        self.assertEqual(self.register().status_code, 201)

    def test_saving_user_again_keeps_api_key(self):
        key = self.register().data['api_key']
        user = User.objects.get()
        user.first_name = 'Changed'
        user.save()
        self.assertEqual(Company.objects.get().api_key, key)

    def test_login(self):
        key = self.register().data['api_key']
        res = self.client.post(LOGIN, ACME, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(set(res.data), {'access', 'company_name', 'api_key'})
        self.assertEqual(res.data['api_key'], key)

    def test_login_invalid(self):
        self.register()
        res = self.client.post(LOGIN, {**ACME, 'password': 'wrong'}, format='json')
        self.assertEqual(res.status_code, 401)
        self.assertIn('detail', res.data)


class QueryTests(BaseTest):
    def setUp(self):
        call_command('seed_kb', verbosity=0, stdout=StringIO())
        self.token = self.register().data['access']
        self.auth(self.token)

    def test_search_is_case_insensitive_and_logged(self):
        res = self.search('SELECT_RELATED')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 3)
        self.assertEqual(len(res.data['results']), 3)
        self.assertEqual(set(res.data['results'][0]), {'id', 'question', 'answer', 'category'})
        self.assertIsInstance(res.data['results'][0]['id'], str)
        log = QueryLog.objects.get()
        self.assertEqual((log.search_term, log.results_count), ('SELECT_RELATED', 3))
        self.assertEqual(log.company.user.username, 'acmecorp')

    def test_matches_answer_text(self):
        self.assertEqual(self.search('load balancer').data['count'], 1)

    def test_no_results_still_logged(self):
        res = self.search('zzz-nothing')
        self.assertEqual((res.status_code, res.data['count'], res.data['results']), (200, 0, []))
        self.assertEqual(QueryLog.objects.get().results_count, 0)

    def test_invalid_search(self):
        for body in ({}, {'search': ''}, {'search': '   '}, {'search': None}, {'search': 'a' * 256}):
            res = self.client.post(QUERY, body, format='json')
            self.assertEqual(res.status_code, 400, body)
        self.assertEqual(QueryLog.objects.count(), 0)

    def test_requires_token(self):
        self.client.credentials()
        self.assertEqual(self.search('jwt').status_code, 401)

    def test_company_in_body_is_ignored(self):
        other = User.objects.create_user('other', 'o@o.com', 'securepass123').company
        self.client.post(QUERY, {'search': 'jwt', 'company': other.id}, format='json')
        self.assertEqual(QueryLog.objects.get().company.user.username, 'acmecorp')

    def test_failed_log_fails_the_request(self):
        self.client.raise_request_exception = False
        with patch('api.views.QueryLog.objects.create', side_effect=RuntimeError):
            self.assertEqual(self.search('jwt').status_code, 500)
        self.assertEqual(QueryLog.objects.count(), 0)


class UsageSummaryTests(BaseTest):
    def setUp(self):
        self.token = self.register().data['access']

    def test_requires_token(self):
        self.assertEqual(self.client.get(SUMMARY).status_code, 401)

    def test_client_forbidden_even_if_superuser(self):
        User.objects.update(is_staff=True, is_superuser=True)
        self.auth(self.token)
        self.assertEqual(self.client.get(SUMMARY).status_code, 403)

    def test_admin_sees_summary(self):
        acme = Company.objects.get()
        other = User.objects.create_user('other', 'o@o.com', 'securepass123').company
        for i, term in enumerate(['a', 'b', 'c', 'd', 'e', 'f'], start=1):
            for n in range(i):
                QueryLog.objects.create(
                    company=acme if n % 2 else other, search_term=term, results_count=0)
        Company.objects.filter(pk=acme.pk).update(role=Company.Role.ADMIN)
        self.auth(self.token)
        res = self.client.get(SUMMARY)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['total_queries'], 21)
        self.assertEqual(res.data['active_companies'], 2)
        self.assertEqual(
            [(t['search_term'], t['count']) for t in res.data['top_search_terms']],
            [('f', 6), ('e', 5), ('d', 4), ('c', 3), ('b', 2)])
