"""Read-only official GitHub source audit; never imports or executes it."""
import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError

from or_discovery.storage import write_json_new

OUT=Path(__file__).resolve().parent/'backend-audit'


def fetch(url):
    request=Request(url,headers={'User-Agent':'OR-Discovery-M4.5-source-audit','Accept':'application/vnd.github+json'})
    with urlopen(request,timeout=25) as response: data=response.read(2*1024*1024+1)
    if len(data)>2*1024*1024: raise ValueError('Audit source exceeds size limit')
    return data


def main():
    for name in ('Danus','Archon'):
        base='https://api.github.com/repos/frenzymath/'+name
        try:
            repo=json.loads(fetch(base)); branch=repo['default_branch']; commit=json.loads(fetch(base+'/commits/'+branch))['sha']
            tree=json.loads(fetch(base+'/git/trees/'+commit+'?recursive=1'))
            paths=[item['path'] for item in tree['tree'] if item['type']=='blob']
        except HTTPError:
            # Public HTML remains available when unauthenticated REST is rate-limited.
            branch='codex' if name=='Danus' else 'main'
            html=fetch(f'https://github.com/frenzymath/{name}/tree/{branch}').decode('utf-8')
            matches=re.findall(r'"currentOid":"([0-9a-f]{40})"',html)
            if not matches: raise ValueError('Cannot pin official branch commit from public metadata')
            commit=matches[0]; repo={'clone_url':f'https://github.com/frenzymath/{name}.git'}
            paths=['README.md','pyproject.toml','LICENSE','danus/orchestration/cli.py','danus/orchestration/__main__.py'] if name=='Danus' else ['README.md','pyproject.toml','LICENSE','src/archon/cli.py','src/archon/commands/prove.py']
        selected=[p for p in paths if p in {'README.md','pyproject.toml','LICENSE','danus/orchestration/cli.py','danus/orchestration/__main__.py','src/archon/cli.py','src/archon/commands/prove.py'}]
        # Only directly relevant dispatch/prove entry points; no repository clone.
        selected+= [p for p in paths if p.startswith('src/archon/') and p.endswith('.py') and ('prove' in p or p.endswith('/cli/__init__.py'))][:3]
        sources=[]
        for path in sorted(set(selected)):
            url=f'https://raw.githubusercontent.com/frenzymath/{name}/{commit}/{path}'
            raw=fetch(url); target=OUT/name/path; target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream: stream.write(raw)
            sources.append({'repository_path':path,'url':url,'path':str(target),'sha256':hashlib.sha256(raw).hexdigest()})
        write_json_new(OUT/name/'audit.json',{'repository_url':repo['clone_url'],'default_branch':branch,'commit_hash':commit,
            'local_clone_present':False,'installed':False,'sources':sources,
            'relevant_tree_paths':[p for p in paths if ('cli' in p or 'orchestration' in p or 'prove' in p) and p.endswith('.py')][:60]})
        print(name,branch,commit,'source files',len(sources))


if __name__=='__main__': main()
