"""Add test-case label if missing. Dry-run by default."""
import argparse,json,pathlib,subprocess,sys
R=pathlib.Path(__file__).resolve().parents[1]
def gh(*a):
 p=subprocess.run(['gh',*a],capture_output=True,text=True,encoding='utf-8')
 if p.returncode:raise RuntimeError(p.stderr.strip() or p.stdout.strip())
 return p.stdout.strip()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--apply',action='store_true');a=ap.parse_args()
 c=json.loads((R/'config.json').read_text(encoding='utf-8'));repo=c['repository'];label=c['test_label']
 labels=json.loads(gh('label','list','--repo',repo,'--limit','1000','--json','name'))
 if label in {x['name'] for x in labels}:print('KEEP label',label);return
 print('CREATE label',label,'in',repo)
 if a.apply:print(gh('label','create',label,'--repo',repo,'--color','1d76db','--description','Initial test case'))
 else:print('DRY RUN: no changes')
if __name__=='__main__':
 try:main()
 except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
