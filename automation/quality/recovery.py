"""Additional source grammars. Never import the scanned package or run a project build."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from automation.quality.scan import measure

SRC = '{http://www.srcML.org/srcML/src}'
POS = '{http://www.srcML.org/srcML/position}'
CONTROL = {'if','for','while','do','catch','ternary'}
FUNCTIONS = {'function','constructor','destructor','lambda'}
TOKEN = re.compile(r'\w+|[^\s\w]')


def cpp(source, lang):
    """Use the preprocessor-aware srcML grammar. Require a lossless source round trip."""
    command=['srcml','--position','-l','C++' if lang=='cpp' else 'C']
    xml = subprocess.run(command,input=source,capture_output=True,timeout=90,check=True).stdout
    root = ET.fromstring(xml)
    code=source.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
    if root.tag!=SRC+'unit' or ''.join(root.itertext())!=code:
        raise ValueError('non-reversible C/C++ parse')
    if any('srcML/error' in n.tag for n in root.iter()):
        raise ValueError('C/C++ error marker')
    file_lines=set()
    routines=[]

    def emit(fragment, line, owner):
        if not fragment:
            return
        for number,text in enumerate(fragment.split('\n'),line):
            if not text.strip():
                continue
            file_lines.add(number)
            if owner is not None:
                owner[2].add(number)
                owner[5].update(('\0'.join(TOKEN.findall(text))+'\0').encode())

    def visit(node, owner, depth, first):
        if node.tag==SRC+'comment':
            return
        name=node.tag[len(SRC):] if node.tag.startswith(SRC) else None
        if name in FUNCTIONS and node.find(SRC+'block') is not None:
            params=node.find(SRC+'parameter_list')
            arity=None
            if params is not None:
                args=params.findall(SRC+'parameter')
                arity=0 if len(args)==1 and ''.join(args[0].itertext()).strip()=='void' else len(args)
            elif name in ('lambda','destructor'):
                arity=0
            owner=[1,0,set(),first,arity,hashlib.sha256()]
            depth=0
            routines.append(owner)
        if owner is not None:
            if name in CONTROL or name=='case' or (name=='operator' and node.text in ('&&','||')):
                owner[0]+=1
            if name in CONTROL or name=='switch':
                depth+=1
                owner[1]=max(owner[1],depth)
        emit(node.text,first,owner)
        for child in node:
            start=int(child.get(POS+'start',str(first)).split(':')[0])
            end=int(child.get(POS+'end',str(start)).split(':')[0])
            visit(child,owner,depth,start)
            emit(child.tail,end,owner)
    visit(root,None,0,1)
    return len(file_lines),[[c,d,len(lines),start,arity,h.hexdigest() if len(lines)>=15 else None]
                            for c,d,lines,start,arity,h in routines if lines]


def read(source,lang):
    """Keep exact tree-sitter matches first. Identify every use of another parser."""
    try:
        return (*measure(source,lang,True),'tree-sitter')
    except ValueError:
        pass
    if lang in ('c','cpp'):
        return (*cpp(source,lang),'srcML 1.2.0')
    if lang in ('ts','tsx'):
        result=subprocess.run(['node',str(Path(__file__).with_name('typescript.cjs')),lang],
                              input=source,stdout=subprocess.PIPE,timeout=40)
        if result.returncode:
            raise ValueError('TypeScript syntax')
        return (*json.loads(result.stdout),'TypeScript 6.0.3')
    if lang=='js':
        result=subprocess.run(['node',str(Path(__file__).with_name('flow.cjs'))],
                              input=source,capture_output=True,timeout=40)
        if result.returncode:
            raise ValueError('Flow syntax')
        return (*json.loads(result.stdout),'Babel Flow 7.28.5')
    if lang=='rust':
        # The pinned grammar predates safe declarations in unsafe external blocks.
        normalized=re.sub(rb'(?m)^([ \t]*(?:pub(?:\([\w:]+\))?[ \t]+)?)safe([ \t]+fn\b)',rb'\1    \2',source)
        # Older grammar rejects qualified struct patterns, attributes on fields
        # in destructuring patterns and casts directly before comparison.
        normalized=re.sub(rb'(\blet\s+\w+)::<\w+>(?=\s*\{)',rb'\1',normalized)
        normalized=re.sub(rb'(?m)^([ \t]*)#\[cfg\(all\(\w+, *\w+\)\)\](?=\n[ \t]+\w+,)',rb'\1',normalized)
        normalized=re.sub(rb'(\b[\w.]+\(\) as \w+) <= ',rb'(\1) <= ',normalized)
    elif lang=='dart':
        normalized=re.sub(rb'(\bextension type \w+(?:\.\w+)?\(\s*\([^()]+\) \w+),(?=\s*\)\s*\{)',rb'\1',source)
    elif lang=='go':
        # New Go permits the type of a composite argument to be inferred. Add a
        # syntactic type token at argument, assignment and return boundaries. Do not change the line map.
        normalized=re.sub(rb'(\b\w+\([ \t]*|,[ \t]*)\{(?=\s*(?:\}|\w+\s*:))',rb'\1Inferred{',source)
        normalized=re.sub(rb'(\breturn[ \t]+|\b\w+[ \t]*=[ \t]*)\{(?=\s*(?:\}|\w+\s*:))',rb'\1Inferred{',normalized)
        normalized=re.sub(rb'\bnew\((?="|\w+\.)',b'alloc(',normalized)
    else:
        raise ValueError('parse')
    if source==normalized:
        raise ValueError('parse')
    return (*measure(normalized,lang,True),'tree-sitter with '+lang+' syntax adapter')
