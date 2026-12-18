import collections
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOST = 'www.yanyonnakornchiangmai.co.th'
ORIGIN = f'https://{HOST}'
LANGUAGES = {'th': 'en', 'en': 'th'}
REQUEST_INTERVAL = 0.2  # seconds
MAXIMUM_REQUESTS = 600


def is_page(path):
    return path == '/' or (path.endswith('.php') and path != '/file.php')


def normalise_url(base, link):
    parts = urllib.parse.urlsplit(urllib.parse.urljoin(base, html.unescape(link.strip())))
    if parts.scheme not in ('http', 'https') or parts.hostname != HOST or parts.path.startswith('/super'):
        return None
    query = [(key, value) for key, value in urllib.parse.parse_qsl(parts.query) if key != 'lang']
    return parts.path or '/', urllib.parse.urlencode(query)


def get_links(body, is_stylesheet = False):
    links = re.findall(r'url\(\s*["\']?([^"\')]+)', body)
    if not is_stylesheet:
        links += re.findall(r'(?:href|src)\s*=\s*["\']([^"\'#][^"\']*)["\']', body)
    return [link for link in links if not link.startswith('data:')]


def fetch(url, accepted_language):
    request = urllib.request.Request(url, headers = {'User-Agent': 'site-export/1.0', 'Accept-Language': accepted_language})
    with urllib.request.urlopen(request, timeout = 30) as response:
        return response.read(), response.headers.get('Content-Type', ''), response.headers.get('Content-Disposition', '')


def main(output):
    queue = collections.deque([('/', '')])
    seen = {('/', '')}
    manifest, errors = [], []
    request_count = 0

    while queue:
        path, query = queue.popleft()
        for language, accepted_language in LANGUAGES.items() if is_page(path) else [('', 'th')]:
            if request_count >= MAXIMUM_REQUESTS:
                sys.exit('Stopped: too many requests')
            full_query = '&'.join(filter(None, [query, f'lang={language}' if language else '']))
            url = f'{ORIGIN}{path}' + (f'?{full_query}' if full_query else '')
            request_count += 1
            time.sleep(REQUEST_INTERVAL)
            try:
                body, content_type, disposition = fetch(url, accepted_language)
            except urllib.error.URLError as error:
                errors.append({'url': url, 'error': str(error)})
                continue

            name = re.sub(r'[^A-Za-z0-9.=_-]+', '_', f'{path.strip("/") or "index"}{"_" + query if query else ""}')
            target = output / (f'pages/{language}/{name}.html' if language else f'files/{name}')
            target.parent.mkdir(parents = True, exist_ok = True)
            target.write_bytes(body)
            manifest.append({
                'path': path, 'query': query, 'language': language, 'type': content_type,
                'disposition': disposition, 'size': len(body), 'file': str(target.relative_to(output)),
            })

            is_stylesheet = 'text/css' in content_type
            if not language and not is_stylesheet:
                continue
            base = url if is_stylesheet else f'{ORIGIN}/'
            for link in get_links(body.decode('utf-8', 'replace'), is_stylesheet):
                found = normalise_url(base, link)
                if found and found not in seen:
                    seen.add(found)
                    queue.append(found)

    (output / 'manifest.json').write_text(json.dumps({'entries': manifest, 'errors': errors}, ensure_ascii = False, indent = 2))
    print(f'{request_count} requests, {len(manifest)} saved, {len(errors)} errors')
    for error in errors:
        print(error)


main(Path(sys.argv[1]))
