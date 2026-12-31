// Parse source text only. No project configuration, plugins from the project or module loading.
const parser = require('@babel/parser');
const {createHash} = require('node:crypto');
if (require('@babel/parser/package.json').version !== '7.28.5') process.exit(1);
const source = require('node:fs').readFileSync(0, 'utf8');
const ast = parser.parse(source, {
  sourceType: 'unambiguous', plugins: [['flow', {all: true}], 'jsx'], tokens: true,
});
const functions = new Set(['FunctionDeclaration','FunctionExpression','ArrowFunctionExpression',
  'ObjectMethod','ClassMethod','ClassPrivateMethod']);
const controls = new Set(['IfStatement','ForStatement','ForInStatement','ForOfStatement',
  'WhileStatement','DoWhileStatement','ConditionalExpression','CatchClause']);
const routines = [], fileLines = new Set();
const owners = [];
function scan(node, owner=null, depth=0) {
  if (!node || typeof node.type !== 'string') return;
  if (functions.has(node.type) && node.body) {
    owner = [1,0,new Set(),node.loc.start.line,node.params.length,createHash('sha256')];
    routines.push(owner);
    owners.push([node.start,node.end,owner]);
    depth = 0;
  }
  if (owner) {
    if (controls.has(node.type) || (node.type === 'SwitchCase' && node.test)
        || node.type === 'LogicalExpression') owner[0]++;
    if (controls.has(node.type) || node.type === 'SwitchStatement') owner[1]=Math.max(owner[1],++depth);
  }
  for (const [key,value] of Object.entries(node)) {
    if (['tokens','comments','leadingComments','trailingComments','innerComments','extra','loc'].includes(key)) continue;
    if (Array.isArray(value)) value.forEach(item => scan(item,owner,depth));
    else if (typeof value === 'object') scan(value,owner,depth);
  }
}
scan(ast.program);
for (const t of ast.tokens) {
  if (typeof t.type === 'string' || t.start === t.end) continue;
  const line = t.loc.start.line;
  fileLines.add(line);
  const match = owners.findLast(([start,end]) => start<=t.start && end>=t.end);
  if (!match) continue;
  match[2][2].add(line);
  match[2][5].update(source.slice(t.start,t.end)+'\0');
}
console.log(JSON.stringify([fileLines.size,routines.filter(r=>r[2].size).map(([c,d,lines,start,args,h])=>
  [c,d,lines.size,start,args,lines.size>=15?h.digest('hex'):null])]));
