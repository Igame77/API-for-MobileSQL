import unittest
from unittest.mock import AsyncMock, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import IntegrityError, OperationalError
from main import create_app
from config import Settings
from api.resources import RESOURCES

KEY = 'test-key-' * 5


class APITests(unittest.TestCase):
    def setUp(self):
        self.connection = AsyncMock()
        self.result = MagicMock()
        self.result.all.return_value = []
        self.result.inserted_primary_key = (7,)
        self.connection.execute.return_value = self.result
        self.engine = MagicMock()
        self.engine.dispose = AsyncMock()
        for method in ('connect', 'begin'):
            getattr(self.engine, method).return_value.__aenter__.return_value = self.connection
        self.client = TestClient(create_app(Settings('mysql+aiomysql://u:p@localhost/test', KEY), self.engine))
        self.headers = {'X-API-Key': KEY}

    def test_health_and_auth(self):
        self.assertEqual(self.client.get('/health').json(), {'status': 'ok'})
        for path in ['/ready', '/tables/ore/get_data/false', '/custom/tables', '/openapi.json']:
            self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.get('/custom/tables', headers={'X-API-Key': 'wrong'}).status_code, 401)
        self.connection.execute.assert_not_called()

    def test_all_resources_and_registry(self):
        for slug, resource in RESOURCES.items():
            with self.subTest(resource=slug):
                self.assertEqual(self.client.get(f'/tables/{slug}/get_data/false', headers=self.headers).status_code, 200)
                self.assertEqual(self.client.get(f'/tables/{slug}/get_headers', headers=self.headers).json(), list(resource.table.c.keys()))
                mapped = {resource.rename.get(k, k) for k in resource.schema.model_fields}
                target = set(resource.table.c.keys())
                if resource.link is not None:
                    target.update(resource.link.c.keys())
                    self.assertIn(resource.link_fk, resource.link.c)
                self.assertFalse(mapped - target, mapped - target)

    def test_query_parameters_and_unknown_columns(self):
        for suffix in ['?limit=0', '?limit=1001', '?offset=-1']:
            self.assertEqual(self.client.get('/tables/ore/get_data/false' + suffix, headers=self.headers).status_code, 422)
        for column, value in [('garbage', '1'), ('id', 'not-an-int')]:
            self.assertEqual(self.client.get(f'/tables/ore/get_by_element/{column}/{value}/false', headers=self.headers).status_code, 422)

    def test_filter_values_are_bound(self):
        value = "x' OR 1=1 --"
        response = self.client.get(f'/tables/production_unit/get_by_element/description/{value}/false', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        query = self.connection.execute.call_args.args[0].compile(dialect=mysql.dialect())
        self.assertNotIn(value, str(query))
        self.assertIn(value, query.params.values())

    def test_creation_validation_and_id(self):
        self.assertEqual(self.client.post('/tables/valve/send_data', json={'power': -1}, headers=self.headers).status_code, 422)
        response = self.client.post('/tables/valve/send_data', json={'power': 5, 'maxPressure': 8, 'maxTemp': 90}, headers=self.headers)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()['id'], 7)
        self.assertEqual(self.connection.execute.call_args.args[0].compile().params['Power'], 5)

    def test_explicit_foreign_keys_required(self):
        self.assertEqual(self.client.post('/tables/sensors/send_data', json={'accuracy': 1, 'date': '2026-12-21'}, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.post('/tables/user_dev/send_data', json={'isValve': True, 'isRelay': False}, headers=self.headers).status_code, 422)

    def test_relay_delete_targets_correct_table(self):
        row = MagicMock()
        row.id = 7
        self.result.all.return_value = [row]
        response = self.client.delete('/tables/relay/delete_by_element/id/7', headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.connection.execute.call_args.args[0].table.name, 'Warning Relay')

    def test_delete_not_found_and_mass_delete_rejected(self):
        self.assertEqual(self.client.delete('/tables/relay/delete_by_element/id/7', headers=self.headers).status_code, 404)
        self.assertEqual(self.client.delete('/tables/relay/delete_by_element/maxDust/7', headers=self.headers).status_code, 422)

    def test_sql_endpoint_disabled(self):
        self.assertEqual(self.client.post('/custom/query', json={'query': 'SELECT 1'}, headers=self.headers).status_code, 410)

    def test_database_errors_do_not_leak(self):
        for exception, status in [(IntegrityError('SECRET SQL', {}, Exception('SECRET PASSWORD')), 409),
                                  (OperationalError('SECRET SQL', {}, Exception('SECRET PASSWORD')), 503)]:
            self.connection.execute.side_effect = exception
            response = self.client.get('/tables/ore/get_data/false', headers=self.headers)
            self.assertEqual(response.status_code, status)
            self.assertNotIn('SECRET', response.text)

    def test_image_export(self):
        response = self.client.get('/tables/ore/get_data/true', headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.content.startswith(b'\x89PNG'))
        self.result.all.return_value = [[1] * 5] * 101
        self.assertEqual(self.client.get('/tables/ore/get_data/true?limit=101', headers=self.headers).status_code, 422)

    def test_openapi_and_headers(self):
        response = self.client.get('/openapi.json', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['paths']), 70)
        self.assertEqual(response.headers['cache-control'], 'no-store')

    def test_configuration_fails_closed(self):
        with self.assertRaises(ValueError):
            Settings('mysql+aiomysql://u:p@localhost/test', 'short')
        with self.assertRaises(ValueError):
            Settings('sqlite:///test', KEY)


if __name__ == '__main__':
    unittest.main()
