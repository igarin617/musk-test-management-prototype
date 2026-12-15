"""One-time CSV -> GitHub Issue -> Projects initial import.

Safe default is dry run. No existing Issue or field is updated, ever.
A partially-created issue can be repaired only with --resume (manifest required).
"""
import argparse
import csv
import datetime as dt
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELD_MAP = {
    'Test ID': 'Test ID', '確認項目No': '確認項目No',
    'テスト区分1': 'テスト区分1', 'テスト区分2': 'テスト区分2',
    'テスト区分3': 'テスト区分3', 'テスト区分4': 'テスト区分4',
    'テスト実行手順': 'テスト実行手順', 'PTN': 'PTN',
    'テスト観点': 'テスト観点', '確認項目': '確認項目',
    '期待値': '期待値', '備考': '備考', '不要ケース': '不要ケース',
    'テスト観点ID': 'テスト観点ID', '同値分割': '同値分割',
    '境界値分析': '境界値分析', 'デシジョンテーブル': 'デシジョンテーブル',
    '状態遷移': '状態遷移', '全網羅': '全網羅',
    '2因子間網羅': '2因子間網羅', '水準網羅': '水準網羅',
    'Team': 'Team', 'Phase': 'Phase', 'Planned Date': 'Planned Date',
    'Actual Date': 'Actual Date', '結果': 'Test Result',
}
REQUIRED = ['Test ID', '確認項目No', '確認項目', 'Team', 'Phase']
DATE_FIELDS = {'Planned Date', 'Actual Date'}
SELECT_FIELDS = {'Team', 'Phase', 'Test Result'}
RESULTS = {'-', '未', 'OK', 'NG', '保', '外'}

def gh(*args):
    proc = subprocess.run(['gh', *map(str, args)], capture_output=True, text=True, encoding='utf-8')
    if proc.returncode:
        raise RuntimeError(f"gh {' '.join(map(str,args[:3]))}: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout.strip()

def load_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers): raise ValueError('CSV has duplicate column names')
        unknown = set(headers) - set(FIELD_MAP)
        if unknown: raise ValueError('Unmapped columns: ' + ', '.join(sorted(unknown)))
        missing = set(REQUIRED) - set(headers)
        if missing: raise ValueError('Missing columns: ' + ', '.join(sorted(missing)))
        rows = list(reader)
    if not rows: raise ValueError('CSV has no data rows')
    seen = set()
    for n, row in enumerate(rows, start=2):
        if None in row: raise ValueError(f'Row {n}: too many values')
        for k in REQUIRED:
            if not (row.get(k) or '').strip(): raise ValueError(f'Row {n}: empty {k}')
        key = row['Test ID'].strip()
        if key in seen: raise ValueError(f'Row {n}: duplicate Test ID {key}')
        seen.add(key)
        for k in DATE_FIELDS:
            if row.get(k): dt.date.fromisoformat(row[k].strip())
        if row.get('結果') and row['結果'].strip() not in RESULTS:
            raise ValueError(f'Row {n}: invalid 結果 {row["結果"]}')
        if len(key) > 90 or any(c in key for c in '[]\r\n'):
            raise ValueError(f'Row {n}: unsafe Test ID')
        for k,v in row.items():
            if v is not None and len(v) > 9000:
                raise ValueError(f'Row {n}: long value in {k}; verify GitHub field limits')
    return headers, rows

def field_meta(number, owner):
    raw = json.loads(gh('project','field-list',number,'--owner',owner,'--format','json','--limit','100'))
    fields = raw['fields'] if isinstance(raw,dict) else raw
    return {f['name']: f for f in fields}

def get_options(field):
    return {x['name'] for x in field.get('options', [])}

def check_fields(headers, rows, fields):
    needed = {
        FIELD_MAP[k]
        for k in headers
        if any((r.get(k) or '').strip() for r in rows)
    }

    missing = needed - set(fields)
    if missing:
        raise ValueError(
            'Missing Project fields: ' + ', '.join(sorted(missing))
        )

    for name in needed:
        f = fields[name]

        expected = (
            'DATE' if name in DATE_FIELDS
            else 'SINGLE_SELECT' if name in SELECT_FIELDS
            else 'TEXT'
        )

        actual = (f.get('dataType') or '').upper()
        object_type = (f.get('type') or '').upper()

        if actual:
            if actual != expected:
                raise ValueError(
                    f'Field {name}: expected {expected}, actual {actual}'
                )

        elif object_type == 'PROJECTV2SINGLESELECTFIELD':
            if expected != 'SINGLE_SELECT':
                raise ValueError(
                    f'Field {name}: expected {expected}, '
                    f'actual SINGLE_SELECT'
                )

        elif object_type == 'PROJECTV2ITERATIONFIELD':
            raise ValueError(
                f'Field {name}: iteration field is not supported'
            )

        else:
            print(
                f'WARNING: {name}: actual data type could not '
                f'be verified ({object_type})'
            )

        if name in SELECT_FIELDS:
            options = get_options(f)

            if options:
                values = {
                    r[k].strip()
                    for r in rows
                    for k in headers
                    if FIELD_MAP[k] == name
                    and (r.get(k) or '').strip()
                }

                if values - options:
                    raise ValueError(
                        f'Field {name}: missing select choices '
                        f'{values - options}'
                    )

    return needed

def body(row):
    return '\n'.join(f'**{k}**: {v.strip()}' for k,v in row.items() if v and k not in {'Actual Date','Planned Date','結果'})

def issue_title(row):
    return f"[{row['Test ID'].strip()}] {row['確認項目'].strip()[:90]}"

def existing_issue(repo, test_id):
    # Read all repository issues, including closed; exact prefix comparison.
    # This avoids GitHub search indexing delays for recently created Issues.
    issues = json.loads(gh('issue','list','--repo',repo,'--state','all',
                          '--limit','10000','--json','title,url'))
    matched = [x for x in issues if x.get('title','').startswith(f'[{test_id}] ')]
    if len(matched)>1:raise ValueError(f'Multiple issues found for {test_id}')
    return matched[0]['url'] if matched else None

def read_manifest(path):
    result={}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                x=json.loads(line);result[x['test_id']]=x
    return result

def append_manifest(path, obj):
    with path.open('a',encoding='utf-8') as f:f.write(json.dumps(obj,ensure_ascii=False)+'\n')

def set_fields(number,owner,url,row):
    for csv_col,field in FIELD_MAP.items():
        value=(row.get(csv_col) or '').strip()
        if not value:continue
        cmd=['project','item-edit',number,'--owner',owner,'--url',url,'--field',field]
        if field in DATE_FIELDS:cmd+=['--date',value]
        elif field in SELECT_FIELDS:cmd+=['--value',value]
        else:cmd+=['--text',value]
        gh(*cmd)

def run(args):
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
    repo=config['repository'];owner=config['owner'];project=config['test_project_number']
    headers,rows=load_csv(args.csv)
    print(f'CSV validated: {len(rows)} rows, {len(headers)} columns; repo={repo}; project={project}')
    # Dry-run can be used offline; --check-remote explicitly checks fields and duplicates.
    if args.check_remote or args.apply:
        fields=field_meta(project,owner)
        check_fields(headers,rows,fields)
        print('Remote field definitions checked')
    else:fields=None
    manifest_path=pathlib.Path(args.manifest)
    manifest=read_manifest(manifest_path)
    if not args.apply:
        for row in rows:
            print('PLAN',row['Test ID'],issue_title(row))
        print('DRY RUN: no GitHub writes')
        return
    if not args.confirm_initial:raise ValueError('--apply requires --confirm-initial')
    # Preflight all rows before the first mutation. A successful previous import is never re-run.
    for row in rows:
        tid=row['Test ID'].strip()
        previous=manifest.get(tid)
        if previous and previous.get('status')=='completed':
            raise ValueError(f'{tid}: already imported; CSV re-import is unsupported')
        if previous and not args.resume:
            raise ValueError(f'{tid}: previous partial import; inspect manifest and use --resume only to repair')
        found=existing_issue(repo,tid)
        if found and not (args.resume and previous and previous.get('url')==found):
            raise ValueError(f'{tid}: existing issue {found}; stop to prevent duplicate')
        if args.resume and previous and previous.get('url') and found!=previous['url']:
            raise ValueError(f'{tid}: resume URL mismatch')
    for row in rows:
        tid=row['Test ID'].strip()
        previous=manifest.get(tid)
        if previous and previous.get('status')=='completed':continue
        url=previous['url'] if previous and args.resume and previous.get('url') else None
        if not url:
            url=gh('issue','create','--repo',repo,'--title',issue_title(row),'--body',body(row),'--label',config['test_label'])
            append_manifest(manifest_path,{'test_id':tid,'url':url,'status':'issue_created'})
        try:
            gh('project','item-add',project,'--owner',owner,'--url',url)
            append_manifest(manifest_path,{'test_id':tid,'url':url,'status':'project_added'})
            set_fields(project,owner,url,row)
            append_manifest(manifest_path,{'test_id':tid,'url':url,'status':'completed'})
            print('COMPLETED',tid,url)
        except Exception as e:
            append_manifest(manifest_path,{'test_id':tid,'url':url,'status':'partial','error':str(e)})
            raise RuntimeError(f'PARTIAL: {tid} {url}. Inspect manifest and GitHub before --resume') from e

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--csv',required=True)
    ap.add_argument('--check-remote',action='store_true')
    ap.add_argument('--apply',action='store_true')
    ap.add_argument('--confirm-initial',action='store_true')
    ap.add_argument('--resume',action='store_true',help='Repair a partial run using its manifest, never bulk update')
    ap.add_argument('--manifest',default='initial_import_manifest.jsonl')
    a=ap.parse_args()
    try:run(a)
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
if __name__=='__main__':main()
