"""Read-only remote project and repository preflight."""
import json,pathlib,subprocess,sys
R=pathlib.Path(__file__).resolve().parents[1]
def run(*args):
 p=subprocess.run(['gh',*map(str,args)],capture_output=True,text=True,encoding='utf-8')
 if p.returncode:raise RuntimeError(p.stderr.strip() or p.stdout.strip())
 return p.stdout.strip()
def main():
 c=json.loads((R/'config.json').read_text(encoding='utf-8'))
 print('Repository:',c['repository'])
 print('Repository metadata:',run('repo','view',c['repository'],'--json','name,visibility'))
 for kind,num in [('test',c['test_project_number']),('defect',c['defect_project_number'])]:
  project=json.loads(run('project','view',num,'--owner',c['owner'],'--format','json'))
  fields=json.loads(run('project','field-list',num,'--owner',c['owner'],'--format','json','--limit','100'))
  fields=fields.get('fields',fields) if isinstance(fields,dict) else fields
  print(kind,'Project:',project.get('title'),'#',num,'fields:',len(fields))
  expected=json.loads((R/f'{kind}_fields.json').read_text(encoding='utf-8'))
  missing=[f['name'] for f in expected if f['name'] not in {x['name'] for x in fields}]
  print('Missing fields:',missing or 'none')
 print('No changes made')
if __name__=='__main__':
 try:main()
 except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
