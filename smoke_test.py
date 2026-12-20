"""Live smoke test against the deployed HTTPS API; cleans up only its own records."""
import json
import os
import ssl
import urllib.request
import urllib.error
from pathlib import Path

BASE = os.environ.get('API_BASE_URL', 'https://46.17.101.193:8088')
KEY = os.environ['API_KEY']
CONTEXT = ssl.create_default_context(cafile=os.environ['API_CA_FILE'])
created = []


def call(method, path, body=None, status=200, auth=True):
    headers = {'X-API-Key': KEY} if auth else {}
    if body is not None:
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers=headers, method=method)
    try:
        response = urllib.request.urlopen(request, context=CONTEXT, timeout=20)
    except urllib.error.HTTPError as exc:
        response = exc
    raw = response.read()
    assert response.status == status, (method, path, response.status, raw[:300])
    return json.loads(raw) if response.headers.get_content_type() == 'application/json' else raw


def add(slug, payload):
    result = call('POST', f'/tables/{slug}/send_data', payload, 201)
    created.append((slug, result['id']))
    return result['id']


def run():
    from api.resources import RESOURCES
    call('GET', '/health', auth=False)
    call('GET', '/ready')
    call('GET', '/custom/tables', status=401, auth=False)
    call('GET', '/openapi.json')
    call('POST', '/custom/query', {'query': 'SELECT 1'}, 410)
    for slug, resource in RESOURCES.items():
        call('GET', f'/tables/{slug}/get_data/false')
        call('GET', f'/tables/{slug}/get_headers')
    relay = add('relay', {'maxDust': 1, 'maxConcentration': 2})
    valve = add('valve', {'power': 1, 'maxPressure': 2, 'maxTemp': 90})
    device = add('user_dev', {'isValve': True, 'isRelay': True, 'warning_relay_id': relay, 'warning_valve_id': valve})
    sensor = add('sensors', {'accuracy': 1, 'date': '2026-12-21', 'user_dev_id': device})
    tower = add('absort_tower', {'accuracy': 1})
    ciclon = add('ciclon', {'pressure': 1, 'concentration': 2})
    furn = add('furn', {'loss': 1, 'date_create': '2026-12-21T00:00:00'})
    unit = add('production_unit', {'description': 'deployment smoke test', 'object_': 'test',
                'absortion_tower_id': tower, 'ciclon_id': ciclon, 'furn_id': furn, 'sensor_id': sensor})
    ore = add('ore', {'weight': 1, 'content': 2, 'waste': 0, 'production_unit_id': unit})
    add('pressure_detector', {'pressure': 1, 'maxLoss': 2, 'type_pressure': 'test', 'title_pressure': 'test', 'sensor_id': sensor})
    add('dustiness_detector', {'dustiness': 1, 'energy': 2, 'type_dustiness': 'test', 'sensor_id': sensor})
    add('temp_detector', {'temp': -10, 'type_temp': 'test', 'title_temp': 'test', 'sensor_id': sensor})
    add('so2_detector', {'maxConcentration': 1, 'type_so2': 'test', 'title_so2': 'test', 'sensor_id': sensor})
    before = call('GET', '/tables/temp_detector/get_data/false')
    call('POST', '/tables/temp_detector/send_data', {'temp': 1, 'type_temp': 'rollback',
         'title_temp': 'rollback', 'sensor_id': 2147483647}, status=409)
    assert call('GET', '/tables/temp_detector/get_data/false') == before, 'Failed linked insert was not rolled back'
    rows = call('GET', f'/tables/ore/get_by_element/id/{ore}/false')
    assert rows[0][0] == ore
    png = call('GET', '/tables/ore/get_data/true')
    assert png.startswith(b'\x89PNG')
    call('DELETE', f'/tables/relay/delete_by_element/id/{relay}', status=409)
    print('PASS: TLS verified, auth, readiness, OpenAPI, 13 reads/creates, FK conflict, filter, PNG, disabled SQL')


if __name__ == '__main__':
    try:
        run()
    finally:
        for slug, row_id in reversed(created):
            call('DELETE', f'/tables/{slug}/delete_by_element/id/{row_id}')
        print('Smoke-test records removed.')
