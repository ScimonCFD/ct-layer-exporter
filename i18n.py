"""Small Spanish/English/Italian catalogue, including formatted status messages."""
import json
import os
import re
from pathlib import Path
from runtime_paths import workspace_root

CATALOG=json.loads(Path(__file__).with_name('translations.json').read_text(encoding='utf-8'))
LANGUAGES={'es':'Español','en':'English','it':'Italiano'}
_language='es'
_PRINTF=re.compile(r'(?<!%)%(?:[-+0 #]*\d*(?:\.\d+)?)?[sdf]')


def set_language(language):
    global _language
    if language not in LANGUAGES:raise ValueError('Unsupported language: '+str(language))
    _language=language


def current_language():return _language


def _pattern(source):
    parts=[];last=0
    for token in _PRINTF.finditer(source):
        parts.append(re.escape(source[last:token.start()].replace('%%','%')))
        parts.append('(.+?)' if token.group().endswith('s') else r'([+\-]?\d+(?:\.\d+)?)')
        last=token.end()
    parts.append(re.escape(source[last:].replace('%%','%')))
    return ''.join(parts)


_TEMPLATES=[(source,re.compile(_pattern(source),re.DOTALL)) for source in CATALOG if _PRINTF.search(source)]
_FRAGMENTS=sorted((source for source in CATALOG if '%s' not in source and not any(t.group().endswith('s') for t in _PRINTF.finditer(source))),key=len,reverse=True)
_FRAGMENT_RE=re.compile('|'.join('(?P<t%d>%s)'%(i,_pattern(source)) for i,source in enumerate(_FRAGMENTS)))


def _render(source,match,language,depth):
    values=iter(match.groups())
    return _PRINTF.sub(lambda token:translate(next(values),language,depth+1),CATALOG[source][language]).replace('%%','%')


def translate(text,language=None,_depth=0):
    language=language or _language
    if language=='es' or not text or _depth>4:return text
    if text in CATALOG:return CATALOG[text][language]
    if '\n' in text:return '\n'.join(translate(line,language,_depth+1) for line in text.split('\n'))
    for source,pattern in _TEMPLATES:
        match=pattern.fullmatch(text)
        if match:return _render(source,match,language,_depth)
    def fragment(match):
        # Numeric template groups are nested inside the selected alternative.
        name=next(name for name,value in match.groupdict().items() if value is not None)
        source=_FRAGMENTS[int(name[1:])]
        if not _PRINTF.search(source):return CATALOG[source][language]
        return _render(source,re.fullmatch(_pattern(source),match.group(name),re.DOTALL),language,_depth)
    return _FRAGMENT_RE.sub(fragment,text)


def preferences_path():
    return Path(os.environ.get('CT_EXPORT_UI_PREFERENCES',str(workspace_root()/'ct_export/ui_preferences.json')))


def load_language():
    override=os.environ.get('CT_EXPORT_UI_LANGUAGE')
    if override in LANGUAGES:return override
    try:language=json.loads(preferences_path().read_text(encoding='utf-8')).get('language','es')
    except (OSError,ValueError,TypeError,AttributeError):return 'es'
    return language if language in LANGUAGES else 'es'


def save_language(language):
    path=preferences_path();path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps({'language':language},indent=2)+'\n')
