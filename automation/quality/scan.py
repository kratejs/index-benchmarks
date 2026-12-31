"""Parse Git blobs as data. Never run project code, package installers or build scripts."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import tempfile



EXTENSIONS = {'.c':'c','.cc':'cpp','.cpp':'cpp','.cxx':'cpp','.cs':'cs','.dart':'dart','.go':'go', '.rs':'rust', '.js':'js', '.cjs':'js', '.mjs':'js',
              '.jsx':'js', '.ts':'ts', '.mts':'ts', '.cts':'ts', '.tsx':'tsx'}
IGNORE = re.compile(r'(^|[./_-])(__tests__|__mocks__|tests?|testdata|specs?|stories|fixtures?|benches|benchmarks?|examples?|vendor|node_modules|dist|generated|mock|snapshots?|min)([./_-]|$)', re.I)
FUNCTION = {'function_definition','lambda_expression','local_function_statement','constructor_declaration','function_declaration','function_expression','method_definition','generator_function_declaration',
            'generator_function','arrow_function','function_item','method_declaration','func_literal','closure_expression'}
CONTROL = {'if_statement','if_expression','for_statement','for_in_statement','for_expression','while_expression',
           'while_statement','do_statement','loop_expression','ternary_expression','conditional_expression','catch_clause'}
CONTAINERS = {'switch_statement','match_expression','expression_switch_statement','type_switch_statement','select_statement'}
CASES = {'switch_case','match_arm','expression_case','type_case','communication_case'}


@lru_cache
def parser(lang):
    from tree_sitter import Language, Parser
    import tree_sitter_go, tree_sitter_javascript, tree_sitter_rust, tree_sitter_typescript
    import tree_sitter_c, tree_sitter_cpp, tree_sitter_c_sharp, tree_sitter_dart
    grammars = dict(c=tree_sitter_c.language,cpp=tree_sitter_cpp.language,cs=tree_sitter_c_sharp.language,
                    dart=tree_sitter_dart.language,js=tree_sitter_javascript.language, ts=tree_sitter_typescript.language_typescript,
                    tsx=tree_sitter_typescript.language_tsx, rust=tree_sitter_rust.language, go=tree_sitter_go.language)
    return Parser(Language(grammars[lang]()))


def parameter_count(node):
    params=node.child_by_field_name('parameters')
    if params is None and node.child_by_field_name('parameter') is not None:
        return 1
    if params is None:
        heads=[node]
        while heads:
            head=heads.pop()
            if head.type in ('parameters','parameter_list','formal_parameters','formal_parameter_list','closure_parameters'):
                params=head
                break
            heads.extend(c for c in head.named_children if 'declarator' in c.type or 'signature' in c.type or 'parameter' in c.type)
    if params is None:
        return 0 if node.type in ('closure_expression','lambda_expression') else None
    children=[c for c in params.named_children if 'comment' not in c.type and c.type!='self_parameter']
    if len(children)==1 and children[0].text==b'void':
        return 0
    return len(children)


def measure(source, lang, detail=False):
    root = parser(lang).parse(source).root_node
    if root.has_error:
        raise ValueError('parse')
    routines = []
    file_lines=set()
    # Keep a separate owner for each nested function. Attribute only executable tokens and braces.
    stack = [(root, None, 0)]
    while stack:
        node, owner, depth = stack.pop()
        kind = node.type
        if 'comment' in kind:
            continue
        if lang == 'rust' and kind in ('mod_item','function_item'):
            attr = node.prev_named_sibling
            if attr and attr.type == 'attribute_item' and re.search(rb'#\s*\[\s*(?:test\b|cfg\(test\))',attr.text):
                continue
        dart_head=node.prev_named_sibling if lang=='dart' and kind=='function_body' else None
        if dart_head or (kind in FUNCTION and node.child_by_field_name('body') is not None):
            owner = [1, 0, set(), node.start_point.row+1]
            if detail:
                owner.extend([parameter_count(dart_head or node),hashlib.sha256()])
            routines.append(owner)
            depth = 0
        if detail and not node.child_count:
            file_lines.add(node.start_point.row)
            if owner is not None:
                owner[5].update(node.text+b'\0')
        if owner is not None:
            if kind in CONTROL or kind in CASES:
                owner[0] += 1
            if kind in CONTROL or kind in CONTAINERS:
                depth += 1
                owner[1] = max(owner[1], depth)
            if kind == 'binary_expression':
                op = node.child_by_field_name('operator')
                if op and op.type in ('&&','||','??'):
                    owner[0] += 1
            if not node.child_count:
                owner[2].add(node.start_point.row)
        stack.extend((child, owner, depth) for child in reversed(node.children))
    if detail:
        return len(file_lines),[[c,d,len(lines),start,args,h.hexdigest() if len(lines)>=15 else None]
                                for c,d,lines,start,args,h in routines if lines]
    return [(c,d,len(lines),start) for c,d,lines,start in routines if lines]


def selected(name):
    if 'compiled' in Path(name).parts:
        return False
    return Path(name).suffix in EXTENSIONS and not IGNORE.search(name) and not name.endswith('.d.ts')


def generated(raw):
    # Match common source header notices only, not string literals in a routine.
    notice = (rb'(?i)^(?:@generated\b|code generated by\b|do not edit[. !]|'
              rb'(?:(?:this )?file (?:is |was )?)?(?:@?generated by |auto[- ]?generated\b|automatically generated\b))')
    for line in raw[:1024].splitlines():
        line = line.strip()
        if not line:
            continue
        if not line.startswith((b'//', b'/*', b'*')):
            break
        if re.match(notice, line.lstrip(b'/* ')):
            return True
    return False


def collect(k, extended=False, destination=Path(".")):
    from automation.quality.extended import COMPONENTS, VERSION, practices, derive, validate
    if extended:
        from automation.quality.audit import COMPONENTS, VERSION, validate
        from automation.quality.recovery import read
    entry = COMPONENTS[k]
    revision = entry['revision']
    if not re.fullmatch(r'[\w.-]+/[\w.-]+',entry['repo']) or not re.fullmatch('[0-9a-f]{40}',revision):
        raise ValueError('Invalid source')
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args, data=None):
            return subprocess.check_output(['git','-c','core.hooksPath=/dev/null',*args],cwd=tmp,input=data)
        git('init','-q')
        git('remote','add','origin','https://github.com/'+entry['repo']+'.git')
        git('config','remote.origin.promisor','true')
        git('config','remote.origin.partialclonefilter','blob:none')
        git('fetch','--quiet','--no-tags','--filter=blob:none','--depth=1','origin',revision)
        if git('rev-parse','FETCH_HEAD').decode().strip() != revision:
            raise ValueError('Wrong revision')
        inventory=git('ls-tree','--name-only','-r','-z',revision).decode('utf-8','replace').split('\0')
        signals=practices(inventory)
        names = {}
        for line in git('ls-tree','-r','-z',revision,'--',*entry['paths']).split(b'\0'):
            if not line:
                continue
            meta, raw = line.split(b'\t',1)
            mode, _, blob = meta.decode().split()
            name = raw.decode()
            if mode in ('100644','100755') and selected(name):
                names[name] = blob
        if not names:
            raise ValueError('No implementation files')
        # Batch the pinned objects instead of doing one network round trip per file.
        # The checks below still require each selected file to match the original tree.
        objects = sorted(set(names.values()))
        for start in range(0, len(objects), 256):
            want = ''.join(blob+'\n' for blob in objects[start:start+256])
            git('-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '--quiet', '--no-tags',
                '--no-write-fetch-head', '--no-recurse-submodules', '--stdin', 'origin', data=want.encode())
        paths = b''.join(name.encode()+b'\0' for name in names)
        git('--literal-pathspecs','checkout',revision,'--pathspec-from-file=-','--pathspec-file-nul',data=paths)
        langs = Counter()
        parsers = Counter()
        rejected, evidence, skipped = {}, [], []
        for name, blob in sorted(names.items()):
            raw = (Path(tmp)/name).read_bytes()
            if hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest() != blob:
                raise ValueError('Checkout differs from Git')
            if generated(raw):
                skipped.append(name)
                continue
            lang = EXTENSIONS[Path(name).suffix]
            if len(raw)>(8 if extended else 1)*1024*1024:
                rejected[name]='size'
                continue
            try:
                if extended:
                    lines,rows,method = read(raw,lang)
                    parsers[method]+=1
                else:
                    lines,rows = measure(raw,lang,True)
            except ValueError:
                rejected[name]='parse'
                continue
            langs[lang] += 1
            evidence.append(dict(path=name,blob=blob,rows=rows,lines=lines))
        summary,result,example=derive(evidence,len(evidence)+len(rejected))
        payload=json.dumps(evidence,separators=(',',':')).encode()
        result=dict(product=k,version=VERSION,index_weight=0,ranked=False,source=entry,summary=summary,
                    languages=dict(langs),practices=signals,rejected=rejected,skipped_headers=skipped,
                    example=example,details_sha256=hashlib.sha256(payload).hexdigest(),result=result)
        if extended:
            result['parsers']=dict(parsers)
        validate(k,result)
        (destination/'quality.json').write_text(json.dumps(result))
        (destination/'functions.json').write_bytes(payload)
        print(k, result['languages'], result['result'])


if __name__ == '__main__':
    collect(sys.argv[1])
