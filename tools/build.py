import html
import json
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

HOST = 'www.yanyonnakornchiangmai.co.th'
LANGUAGES = ['th', 'en']
DEFAULT_LANGUAGE = 'th'
DEFAULT_KEY = 'default'
CONTENT_PATTERN = r'(<div class="uk-padding-large">).*?(</div>\s*<script src="assets/theme/dist/js/uikit\.min\.js">)'
GENERATED_FOLDERS = ['assets', 'pages']
PAGES = {
    'home': ('/', DEFAULT_KEY),
    'contents': ('/contents.php', 'contact'),
    'faqs': ('/faqs.php', DEFAULT_KEY),
    'gallery': ('/gallery.php', DEFAULT_KEY),
    'news': ('/news.php', '0-1'),
    'read': ('/read.php', DEFAULT_KEY),
    'report': ('/report.php', DEFAULT_KEY),
    'timetables': ('/timetables.php', DEFAULT_KEY),
}
BUS_TYPES = {'รถบัส': 1, 'รถบัสแอร์': 2, 'รถตู้ VIP': 3, 'Bus': 1, 'Air Conditioned Bus': 2, 'VIP Van': 3}
THATON_NAMES = ['ท่าตอน', 'Thaton']
ROUTE_FANG, ROUTE_THATON = 1, 2
MESSAGES = {
    'th': {
        'not_found': 'ขออภัย ไม่พบหน้าที่คุณต้องการ',
        'home': 'กลับไปหน้าหลัก',
        'no_timetable': 'ขออภัย ไม่พบตารางเวลาเดินรถที่คุณค้นหา',
        'report_title': 'ติชมบริษัท',
        'report': 'แบบฟอร์มออนไลน์ปิดให้บริการแล้ว กรุณาติดต่อบริษัททางโทรศัพท์ 053-215604',
        'contact': 'ดูช่องทางติดต่อทั้งหมด',
    },
    'en': {
        'not_found': 'Sorry, required page does not exist in this site.',
        'home': 'Go back to site home',
        'no_timetable': 'Sorry, no result is found.',
        'report_title': 'Report Form',
        'report': 'The online form is no longer available. Please contact us by phone at 053-215604.',
        'contact': 'See all contact details',
    },
}


def replace_once(pattern, replacement, text, expected = 1):
    result, count = re.subn(pattern, replacement, text, flags = re.S)
    if count != expected:
        raise ValueError(f'Expected {expected} matches, found {count}: {pattern}')
    return result


def to_static_url(url, language):
    parts = urllib.parse.urlsplit(html.unescape(url))
    is_internal = parts.hostname == HOST or (not parts.scheme and not parts.netloc and parts.path.endswith('.php'))
    if not is_internal:
        return url
    path = parts.path.strip('/')
    query = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values = True))
    if path == 'file.php':
        return f'assets/files/{int(query["id"])}.jpg'
    query.setdefault('lang', language)
    return html.escape(f'{path or "."}/?{urllib.parse.urlencode(query)}')


def to_alert(message, link, label):
    return f'<div class="uk-alert uk-alert-warning">{message} <a href="{html.escape(link)}">{label}</a></div>'


def replace_content(text, content):
    return replace_once(CONTENT_PATTERN, lambda match: f'{match[1]}{content}{match[2]}', text)


def clean_page(text, language):
    text = re.sub(r'<li[^>]*>\s*<a href="[^"]*report\.php[^"]*">[^<]*</a>\s*</li>', '', text)
    text = re.sub(r'<p>[^<]*<a href="report\.php[^"]*">[^<]*</a>[^<]*</p>', '', text)
    text = replace_once(r'<p[^>]*>\s*<a href="http://yanyonnakornchiangmai\.com">[^<]*</a>\s*</p>', '', text)
    text = re.sub(r'(<a )(href="[^"]*">\s*<span[^>]*icon: world)', lambda match: f'{match[1]}data-language-link="{"en" if language == "th" else "th"}" {match[2]}', text)
    text = re.sub(r'<form action="timetables\.php" method="post" enctype="[^"]*"', '<form action="timetables.php/" method="get"', text)
    return re.sub(r'(href|src)="([^"]*)"', lambda match: f'{match[1]}="{to_static_url(match[2], language)}"', text)


def to_timetable_row(row, route_type):
    cells = [re.sub(r'<[^>]+>', ' ', cell) for cell in re.findall(r'<td>(.*?)</td>', row, re.S)]
    bus = BUS_TYPES[html.unescape(cells[0]).strip()]
    route = ROUTE_THATON if any(name in cells[2] + cells[3] for name in THATON_NAMES) else ROUTE_FANG
    hidden = '' if route_type == 1 else ' hidden'
    return row.replace('<tr>', f'<tr data-type="{route_type}" data-route="{route}" data-bus="{bus}"{hidden}>', 1)


def create_timetables(up, down, language):
    rows = [
        to_timetable_row(row, route_type)
        for route_type, text in ((1, up), (2, down))
        for row in re.findall(r'<tr>.*?</tr>', re.search(r'<tbody>(.*?)</tbody>', text, re.S)[1], re.S)
    ]
    no_result = f'<div id="timetable-no-result" class="uk-alert uk-alert-danger" hidden><span uk-icon="icon: warning"></span> {MESSAGES[language]["no_timetable"]}</div>'
    text = replace_once(r'<tbody>.*?</tbody>', lambda match: f'<tbody>{"".join(rows)}</tbody>', up)
    text = replace_once(r'(</form>\s*</div>\s*)<div class="uk-margin">', rf'\1{no_result}<div id="timetable-results" class="uk-margin">', text)
    text = replace_once(r'<form action="timetables\.php/"', '<form id="timetable-form" action="timetables.php/"', text)
    for route_type in (1, 2):
        text = replace_once(rf'<li([^>]*)>(\s*<a href="timetables\.php/\?type={route_type}&amp;route=0&amp;bus=)', rf'<li data-tab-type="{route_type}"\1>\2', text)
    return text


def to_fragment(text):
    return replace_once(r'<base [^>]*>', '<meta name="robots" content="noindex">', text)


def to_shell(text, page, key, base):
    scripts = f'<script src="assets/js/page-loader.js" data-page="{page}" data-built-in-key="{key}"></script>'
    if page == 'timetables':
        scripts += '\n<script src="assets/js/timetables.js"></script>'
    text = replace_once(r'<base [^>]*>', f'<base href="{base}">', text)
    return replace_once(r'</head>', f'{scripts}</head>', text)


def write(path, text):
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_text(text)


def get_key(entry):
    query = dict(urllib.parse.parse_qsl(entry['query']))
    return query['id'] if 'id' in query \
        else f'{query.get("category", 0)}-{query.get("page", 1)}' if entry['path'] == '/news.php' \
        else DEFAULT_KEY


def create_pages(source, entries):
    page_names = {path: name for name, (path, _) in PAGES.items()}
    pages, timetables = {}, {}
    for entry in entries:
        language = entry['language']
        if not language:
            continue
        text = clean_page((source / entry['file']).read_text(), language)
        if entry['path'] == '/timetables.php':
            timetables[entry['query'], language] = text
        else:
            pages[page_names[entry['path']], get_key(entry), language] = text

    for language in LANGUAGES:
        messages = MESSAGES[language]
        template = pages['report', DEFAULT_KEY, language]
        contact = to_alert(messages['report'], f'contents.php/?id=contact&lang={language}', messages['contact'])
        not_found = to_alert(messages['not_found'], f'./?lang={language}', messages['home'])
        pages['report', DEFAULT_KEY, language] = replace_content(template, f'<h2>{messages["report_title"]}</h2>{contact}')
        pages['error', DEFAULT_KEY, language] = replace_content(template, not_found)
        pages['read', DEFAULT_KEY, language] = pages['error', DEFAULT_KEY, language]
        pages['timetables', DEFAULT_KEY, language] = create_timetables(timetables['type=1', language], timetables['type=2', language], language)
    return pages


def main(source, output):
    entries = json.loads((source / 'manifest.json').read_text())['entries']
    pages = create_pages(source, entries)

    for folder in GENERATED_FOLDERS:
        shutil.rmtree(output / folder, ignore_errors = True)
    for (page, key, language), text in pages.items():
        write(output / f'pages/{page}/{key}.{language}.html', to_fragment(text))
    for page, (path, key) in PAGES.items():
        folder = output / path.strip('/')
        write(folder / 'index.html', to_shell(pages[page, key, DEFAULT_LANGUAGE], page, key, '../' if path != '/' else './'))
    write(output / 'index.php/index.html', to_shell(pages['home', DEFAULT_KEY, DEFAULT_LANGUAGE], 'home', DEFAULT_KEY, '../'))
    write(output / '404.html', to_shell(pages['error', DEFAULT_KEY, DEFAULT_LANGUAGE], 'error', DEFAULT_KEY, '/'))
    write(output / 'file.php/index.html', (Path(__file__).parent / 'static/file.html').read_text())

    for entry in entries:
        if entry['language']:
            continue
        is_upload = entry['path'] == '/file.php'
        target = output / (f'assets/files/{entry["query"].removeprefix("id=")}.jpg' if is_upload else entry['path'].strip('/'))
        target.parent.mkdir(parents = True, exist_ok = True)
        shutil.copyfile(source / entry['file'], target)
    for script in ('page-loader.js', 'timetables.js'):
        shutil.copyfile(Path(__file__).parent / 'static' / script, output / 'assets/js' / script)
    print(f'{len(pages)} page variants built')


main(Path(sys.argv[1]), Path(sys.argv[2]))
