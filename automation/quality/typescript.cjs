// Parse in memory only. No module resolution, tsconfig, plugins or type checking.
const ts = require('typescript');
const {createHash} = require('node:crypto');
const file = ts.createSourceFile('snapshot.' + process.argv[2], require('node:fs').readFileSync(0,'utf8'),
                                 ts.ScriptTarget.Latest, true);
if (ts.version !== '6.0.3' || file.parseDiagnostics.length) process.exit(1);
const line = node => file.getLineAndCharacterOfPosition(node.getStart(file)).line+1;
const K = ts.SyntaxKind;
const controls = new Set([K.IfStatement,K.ForStatement,K.ForInStatement,K.ForOfStatement,
                          K.WhileStatement,K.DoStatement,K.ConditionalExpression,K.CatchClause]);
const logical = new Set([K.AmpersandAmpersandToken,K.BarBarToken,K.QuestionQuestionToken]);
const routines = [], fileLines = new Set();
function scan(node, scope=null, depth=0) {
  if (ts.isFunctionLike(node) && node.body) {
    scope = [1,0,new Set(),line(node),node.parameters.length,createHash('sha256')];
    routines.push(scope);
    depth = 0;
  }
  if (scope) {
    if (controls.has(node.kind) || node.kind === K.CaseClause ||
        (ts.isBinaryExpression(node) && logical.has(node.operatorToken.kind))) scope[0]++;
    if (controls.has(node.kind) || node.kind === K.SwitchStatement) scope[1]=Math.max(scope[1],++depth);
  }
  if (node.kind===K.JSDoc || node.kind===K.EndOfFileToken || node.getWidth(file)===0) return;
  const children = node.getChildren(file);
  if (!children.length) {
    fileLines.add(line(node));
    if (scope) {
      scope[2].add(line(node));
      scope[5].update(node.getText(file)+'\0');
    }
  }
  for (const child of children) scan(child,scope,depth);
}
scan(file);
console.log(JSON.stringify([fileLines.size,routines.filter(r=>r[2].size).map(([c,d,lines,start,args,h])=>
  [c,d,lines.size,start,args,lines.size>=15?h.digest('hex'):null])]));
