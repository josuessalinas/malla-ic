"""Extrae los sílabos PDF (formato ULima 2026-2) a JSON.
Uso: python -I extract.py <carpeta_pdfs> <salida.json> <salida.js>
"""
import sys, os, re, json, unicodedata
import pdfplumber

sys.stdout.reconfigure(encoding='utf-8')
SRC, OUT_JSON, OUT_JS = sys.argv[1], sys.argv[2], sys.argv[3]

NIVELES = {'primero':1,'segundo':2,'tercero':3,'cuarto':4,'quinto':5,'sexto':6,
           'septimo':7,'séptimo':7,'octavo':8,'noveno':9,'decimo':10,'décimo':10,
           'uno':1,'dos':2,'tres':3,'cuatro':4,'cinco':5,'seis':6,'siete':7,'ocho':8,'nueve':9,'diez':10}
SUFFIX = re.compile(r'(ción|ciones|sión|siones|miento|mientos|mente|dad|dades|ble|bles|ica|icas|ico|icos|ales|ante|antes|ento|entos|ado|ados|ada|adas|ivo|ivos|iva|ivas|ería|erías)')
SHORT = set('a o y e u de la el en lo al se su un del los las con por para sus que una sin sobre entre como más mas ni'.split())

def norm(s):
    return unicodedata.normalize('NFC', s) if s else s

def make_cleaner(vocab):
    def clean(s):
        if s is None: return ''
        s = norm(s).replace('­', '')
        parts = s.split('\n')
        out = parts[0].strip()
        for nxt in parts[1:]:
            nxt = nxt.strip()
            if not nxt: continue
            m1 = re.search(r'([A-Za-zÁÉÍÓÚáéíóúÑñü]+)$', out)
            m2 = re.match(r'([a-záéíóúñü]+)', nxt)
            join = False
            if out.endswith('-') and m2:
                if not (m1 and m1.group(1).lower() in vocab and len(m1.group(1)) >= 4):
                    out = out[:-1]
                join = True
            elif m1 and m2:
                a, b = m1.group(1), m2.group(1)
                w = (a + b).lower()
                if w in vocab and a.lower() not in vocab:
                    join = True
                elif b not in SHORT and len(a) >= 4 and SUFFIX.fullmatch(b):
                    join = True
                elif len(a) >= 5 and b not in SHORT and len(b) <= 5 and a.lower() not in vocab:
                    join = True
                elif b in ('a', 'o') and a[-1].lower() in 'cgtmpbfvkhjq':
                    join = True
            out = out + ('' if join else ' ') + nxt
        return re.sub(r'\s+', ' ', out).strip()
    return clean

def section(text, start, ends):
    # 'start' admite el numeral romano variable: '[IVX]+. Sumilla'
    m = re.search(r'(?:^|\n)\s*(?:[IVX]+\.\s*)?' + re.escape(re.sub(r'^[IVX]+\.\s*', '', start)), text)
    if not m: return ''
    i = m.end()
    cands = []
    for e in ends:
        pat = re.escape(re.sub(r'^[IVX]+\.\s*', '', e))
        me = re.compile(r'\n\s*(?:[IVX]+\.\s*)?' + pat).search(text, i) if re.match(r'^[IVX]+\.', e) else re.compile(pat).search(text, i)
        if me: cands.append(me.start())
    j = min(cands) if cands else len(text)
    return text[i:j].strip()

def num_paren(s):
    m = re.search(r'\((\d+)\)', s or '') or re.search(r'(\d+)', s or '')
    return int(m.group(1)) if m else None

def split_reqs(s):
    s = (s or '').strip()
    if not s or s.lower() in ('ninguno', 'ninguna', 'no tiene', '-', '—'): return []
    # cada requisito va en su propia línea; "Costos y Presupuestos" es UN curso
    parts = re.split(r'\s*[;\n]\s*', s)
    return [p.strip(' .') for p in parts if p.strip(' .')]

def parse_refs(block):
    refs, cur = [], ''
    lines = [l.strip() for l in block.split('\n') if l.strip()]
    for l in lines:
        starts_new = cur and (cur.rstrip().endswith(('.', ')')) or re.search(r'\((19|20)\d\d', cur)) and (
            re.match(r"^[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚáéíóúñÑüÜ'\-]+( [A-ZÁÉÍÓÚÑ][\wáéíóúñ'\-]+)*,", l)
            or re.match(r'^[A-ZÁÉÍÓÚÑ][^.]{0,80}\((19|20)\d\d', l))
        if starts_new:
            refs.append(cur.strip()); cur = l
        else:
            if cur.endswith('-'): cur = cur[:-1] + l
            else: cur = (cur + ' ' + l) if cur else l
    if cur: refs.append(cur.strip())
    return [re.sub(r'\s+\d{1,2}$', '', x) for x in refs if len(x) > 15]

def parse_pdf(path):
    with pdfplumber.open(path) as pdf:
        texts, tables = [], []
        for pg in pdf.pages:
            texts.append(norm(pg.extract_text() or ''))
            tables.extend(pg.extract_tables())
    full = '\n'.join(texts)
    vocab = set(w.lower() for w in re.findall(r'[A-Za-zÁÉÍÓÚáéíóúÑñü]{3,}', full.replace('\n', ' ')))
    # palabras partidas por salto de línea no deben entrar al vocabulario: se quedan las que aparecen enteras
    clean = make_cleaner(vocab)
    warn = []

    info = {}
    for t in tables:
        if t and t[0] and (t[0][0] or '').strip() == 'Asignatura':
            for r in t:
                if r and r[0]:
                    info[clean(r[0])] = norm(r[1] or '') if len(r) > 1 else ''
            break
    if not info: warn.append('sin tabla de información general')

    nivel_w = clean(info.get('Nivel', '')).lower()
    d = {
        'codigo': clean(info.get('Código', '')),
        'asignatura': clean(info.get('Asignatura', '')),
        'tipo': clean(info.get('Tipo de asignatura', '')),
        'area': clean(info.get('Área', '')),
        'nivel': NIVELES.get(nivel_w, num_paren(nivel_w)),
        'modalidad': clean(info.get('Modalidad', '')),
        'naturaleza': clean(info.get('Naturaleza', '')),
        'requisitos': [clean(x) for x in split_reqs(norm(info.get('Requisito', info.get('Requisitos', ''))))],
        'creditos': num_paren(info.get('Créditos', '')),
        'horasTeoria': num_paren(info.get('Horas de teoría', '')),
        'horasPractica': num_paren(info.get('Horas de práctica', '')),
        'coordinador': clean(info.get('Coordinador', '')),
        'docentes': [clean(x) for x in (info.get('Docentes', '') or '').split('\n') if x.strip()],
    }
    d['sumilla'] = clean(section(full, 'II. Sumilla', ['III. Competencias']))
    d['logroGeneral'] = clean(section(full, 'Logro de aprendizaje general', ['Logros de aprendizaje específicos']))

    # logros específicos
    logros, last = [], None
    for t in tables:
        for r in t:
            if not r: continue
            c0 = (r[0] or '').strip()
            if re.fullmatch(r'L\d+', c0):
                cells = [x for x in r[1:] if x and x.strip()]
                txt = max(cells[:-1] or cells, key=len) if cells else ''
                comp = cells[-1] if len(cells) > 1 and re.fullmatch(r'[A-Z]\d+(,\s*[A-Z]\d+)*', cells[-1].strip()) else ''
                last = {'id': c0, 'texto': clean(txt), 'competencia': comp.strip()}
                logros.append(last)
    d['logros'] = logros

    # programa analítico y evaluaciones: máquina de estados fila a fila sobre todas las tablas
    # (las cabeceras cambian entre sílabos y las tablas se parten entre páginas)
    programa, evals, mode = {}, [], None
    NUM = re.compile(r'\d{1,2}')
    for t in tables:
        for r in t or []:
            v = [x if x is not None else None for x in r]
            v = [x for x in v if x is not None]
            if not v: continue
            flat = [re.sub(r'\s+', '', x or '') for x in v]
            if any(f in ('Semana', 'Sem', 'Sem.') for f in flat) and 'Tema' in flat:
                mode = 'prog'; continue
            if flat and re.match(r'^N\.?º|^N°|^Nº', flat[0]) and any(f.startswith('Peso') for f in flat):
                mode = 'eval'; continue
            s0 = (v[0] or '').strip()
            if mode == 'prog':
                weeks = [int(x) for x in re.findall(r'\d{1,2}', s0)] if re.fullmatch(r'\d{1,2}(\s*(,|y|-|–)\s*\d{1,2})*', s0) else []
                weeks = [x for x in weeks if 1 <= x <= 18]
                if weeks and len(v) < 3:  # fila cuyo tema/contenido está combinado con la semana anterior
                    ev = clean(v[-1]) if len(v) > 1 and NUM.fullmatch((v[-1] or '').strip()) else ''
                    prev = programa[max(programa)] if programa else {'tema': '', 'contenido': ''}
                    for w in weeks:
                        programa.setdefault(w, {'semana': w, 'tema': prev['tema'], 'contenido': prev['contenido'], 'evaluacion': ev, 'continua': True})
                    continue
                if len(v) < 3: continue
                if weeks:
                    tema = clean(v[1]); cont = clean(v[2]); ev = clean(v[3]) if len(v) > 3 else ''
                    for w in weeks:
                        if w in programa:
                            p = programa[w]; p['tema'] = clean(p['tema'] + ' ' + tema); p['contenido'] = clean(p['contenido'] + ' ' + cont); p['evaluacion'] = p['evaluacion'] or ev
                        else:
                            programa[w] = {'semana': w, 'tema': tema, 'contenido': cont, 'evaluacion': ev}
                elif s0 == '' and programa and any((x or '').strip() for x in v[1:3]):
                    p = programa[max(programa)]
                    p['tema'] = clean(p['tema'] + ' ' + (v[1] or ''))
                    p['contenido'] = clean(p['contenido'] + ' ' + (v[2] or ''))
                    if len(v) > 3 and not p['evaluacion']: p['evaluacion'] = clean(v[3])
            elif mode == 'eval':
                v = [clean(x) for x in v]
                if len(v) < 4 or not NUM.fullmatch(v[0]): continue
                pi = next((i for i in range(3, len(v)) if re.fullmatch(r'\d+(?:[.,]\d+)?\s*%?', v[i])), None)
                if pi is None: continue
                peso = float(re.match(r'\d+(?:[.,]\d+)?', v[pi]).group(0).replace(',', '.'))
                rest = v[pi + 1:]
                cal = rest[0] if rest else ''
                logro = next((x for x in rest[1:] if re.match(r'^L\s?\d', x)), '')
                ia = next((x for x in rest if x.lower().startswith('nivel')), '')
                cl = cal.lower()
                modo = 'grupal' if 'grupal' in cl and 'individual' not in cl else 'individual' if 'individual' in cl and 'grupal' not in cl else 'mixta' if cl else ''
                evals.append({'n': int(v[0]), 'semana': int(v[1]) if NUM.fullmatch(v[1]) else (v[1] or None),
                              'tipo': ' '.join(v[2:pi]), 'peso': peso, 'calificacion': cal, 'modo': modo,
                              'logros': re.findall(r'L\s?\d+', logro), 'ia': ia})
    d['programa'] = [programa[k] for k in sorted(programa)]
    d['evaluaciones'] = evals
    d['referencias'] = parse_refs(section(full, 'VIII. Referencias', ['\x00']))

    # validación
    tot = sum(e['peso'] or 0 for e in evals)
    if not evals: warn.append('sin evaluaciones')
    elif abs(tot - 100) > 0.01: warn.append(f'pesos suman {tot}')
    ns = [e['n'] for e in evals]
    if ns != list(range(1, len(ns) + 1)): warn.append(f'numeración evaluaciones {ns}')
    prog_ev = sorted({int(x) for p in d['programa'] for x in re.findall(r'\d+', p['evaluacion'])})
    if evals and prog_ev and prog_ev != ns: warn.append(f'programa marca evaluaciones {prog_ev}')
    for e in evals:
        wk = [p['semana'] for p in d['programa'] if str(e['n']) in re.findall(r'\d+', p['evaluacion'])]
        if wk and isinstance(e['semana'], int) and e['semana'] not in wk: warn.append(f'ev{e["n"]} semana {e["semana"]} vs programa {wk}')
    if len(d['programa']) < 14: warn.append(f'programa con {len(d["programa"])} semanas')
    if not d['creditos']: warn.append('sin créditos')
    if not d['referencias']: warn.append('sin referencias')
    return d, warn

files = sorted(f for f in os.listdir(SRC) if f.lower().endswith('.pdf'))
cursos, report = {}, {}
for f in files:
    code_file = f.split('_')[0]
    try:
        d, w = parse_pdf(os.path.join(SRC, f))
    except Exception as ex:
        report[f] = [f'ERROR {ex!r}']; continue
    if d['codigo'] and d['codigo'] != code_file: w.append(f'código en PDF {d["codigo"]} ≠ archivo {code_file}')
    if d['codigo'] and d['codigo'] != code_file: d['codigoEnPdf'] = d['codigo']
    d['codigo'] = code_file
    d['archivo'] = f
    cursos[code_file] = d
    if w: report[f] = w

data = {'ciclo': '2026-2', 'fuente': 'Sílabos oficiales ULima (PDF)', 'cursos': cursos}
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, 'w', encoding='utf-8') as fh:
    json.dump(data, fh, ensure_ascii=False, indent=1)
with open(OUT_JS, 'w', encoding='utf-8') as fh:
    fh.write('/* Generado desde los sílabos PDF 2026-2. No editar a mano. */\n')
    fh.write('window.SILABOS_DATA=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
print(f'{len(cursos)} cursos extraídos de {len(files)} PDFs')
for f, w in report.items():
    print(' ⚠', f, '→', '; '.join(w))
