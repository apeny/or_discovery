"""Read repository Python AST and capture argparse construction without execution."""
import argparse
import ast
import hashlib
import importlib
import json
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent

def save(name,data):
    with (OUT/name).open('x',encoding='utf-8') as stream: json.dump(data,stream,ensure_ascii=False,indent=2); stream.write('\n')

def function(node):
    return {'name':node.name,'signature':node.name+'('+ast.unparse(node.args)+')'+(' -> '+ast.unparse(node.returns) if node.returns else ''),
        'line':node.lineno,'doc':ast.get_docstring(node),'decorators':[ast.unparse(d) for d in node.decorator_list]}

modules=[]
for path in sorted((ROOT/'src/or_discovery').rglob('*.py')):
    text=path.read_text(encoding='utf-8-sig'); tree=ast.parse(text); classes=[]; functions=[]; constants={}
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and not node.name.startswith('_'): functions.append(function(node))
        if isinstance(node,ast.ClassDef):
            fields=[]
            for child in node.body:
                if isinstance(child,ast.AnnAssign) and isinstance(child.target,ast.Name):
                    fields.append({'name':child.target.id,'type':ast.unparse(child.annotation),'default':ast.unparse(child.value) if child.value else None})
            classes.append({'name':node.name,'bases':[ast.unparse(x) for x in node.bases],'line':node.lineno,'doc':ast.get_docstring(node),
                'decorators':[ast.unparse(d) for d in node.decorator_list],'fields':fields,
                'methods':[function(x) for x in node.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) and (not x.name.startswith('_') or x.name=='__init__')]})
        if isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name) and target.id.isupper():
                    try: value=ast.literal_eval(node.value); json.dumps(value); constants[target.id]=value
                    except (ValueError,TypeError,OverflowError): pass
    modules.append({'path':path.relative_to(ROOT).as_posix(),'module':'.'.join(path.relative_to(ROOT/'src').with_suffix('').parts),
        'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'doc':ast.get_docstring(tree),'classes':classes,'functions':functions,'constants':constants})
save('source-index.json',modules)

ENTRIES=[('or_discovery','or_discovery.cli','_parser'),('or_discovery.research','or_discovery.research','_parser'),
 ('or_discovery.experiments','or_discovery.experiments.cli','parser'),('or_discovery.discovery','or_discovery.discovery.cli','parser'),
 ('or_discovery.conjectures','or_discovery.conjectures.cli','parser'),('or_discovery.conjectures.generation','or_discovery.conjectures.generation',None),
 ('or_discovery.conjectures.review','or_discovery.conjectures.review',None),('or_discovery.conjectures.search','or_discovery.conjectures.counterexample_search.cli',None),
 ('or_discovery.conjectures.refine','or_discovery.conjectures.refinement.cli',None),
 ('or_discovery.proof_preparation','or_discovery.proof_preparation.cli','parser'),('or_discovery.proof_execution','or_discovery.proof_execution.cli','parser')]
class Captured(Exception): pass
parsers=[]
for entry,module_name,factory in ENTRIES:
    module=importlib.import_module(module_name)
    if factory: root=getattr(module,factory)()
    else:
        found=[]
        def capture(self,*args,**kwargs): found.append(self); raise Captured()
        with patch.object(argparse.ArgumentParser,'parse_args',capture):
            try: module.main([])
            except Captured: pass
        assert len(found)==1; root=found[0]
    def visit(parser,parts):
        actions=[]; child_actions=[]
        for action in parser._actions:
            if isinstance(action,argparse._SubParsersAction): child_actions.append(action); continue
            def simple(x):
                if isinstance(x,(str,int,float,bool,type(None))): return x
                if isinstance(x,(list,tuple)): return [simple(y) for y in x]
                return str(x)
            actions.append({'options':action.option_strings,'dest':action.dest,'required':action.required,'nargs':action.nargs,
                'default':simple(action.default),'choices':simple(action.choices),'help':action.help,
                'kind':type(action).__name__,'type':getattr(action.type,'__name__',None)})
        parsers.append({'entry':entry,'module':module_name,'command':parts,'usage':parser.format_usage().strip(),
            'help':parser.format_help(),'arguments':actions})
        for action in child_actions:
            for name,child in action.choices.items(): visit(child,[*parts,name])
    visit(root,[])
save('cli-index.json',parsers)
print(json.dumps({'source_modules':len(modules),'cli_entrypoints':len(ENTRIES),'command_paths':len(parsers)},ensure_ascii=True))
