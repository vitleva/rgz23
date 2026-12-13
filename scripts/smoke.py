"""Smoke-тест на поднятом стенде; любая ошибка завершает процесс ненулевым кодом."""
import json
import os
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

BASE = os.getenv('BASE_URL', 'http://127.0.0.1:8000')
PREFIX = '/api/v1/theses'


def call(method, path, body=None, role=None, expected=200):
    headers = {'Content-Type': 'application/json'}
    if role:
        headers.update({'X-Role': role, 'X-Actor': 'SmokeTest'})
    request = Request(BASE + path, method=method, headers=headers,
                      data=json.dumps(body).encode() if body is not None else None)
    with urlopen(request, timeout=5) as response:
        assert response.status == expected, response.status
        return json.load(response)


def main():
    for _ in range(60):
        try:
            if call('GET', '/health') == {'status': 'ok', 'db': 'ok'}:
                break
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2)
    else:
        raise RuntimeError('Стенд не отвечает на /health')
    thesis = call('POST', PREFIX, {'title': 'Smoke test', 'student_name': 'Test Student',
                  'group_name': 'FBI-31', 'supervisor_name': 'Test Supervisor',
                  'reviewer_name': 'Test Reviewer', 'document_url': 'https://example.org/vkr.pdf'},
                  'student', 201)
    assert thesis['status'] == 'draft'
    result = call('POST', f"{PREFIX}/{thesis['id']}/actions/submit", {'comment': 'Smoke'}, 'student')
    assert result['status'] == 'supervisor_review'
    print('Smoke test passed: health 200, create 201, submit 200')


if __name__ == '__main__':
    main()
