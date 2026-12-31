import unittest
from automation.quality.recovery import read,cpp


class ExtraSyntax(unittest.TestCase):
    def test_cpp(self):
        lines,rows=cpp(b'int f(int a, int b) {\n if(a && b) return a;\n return b;\n}\n','cpp')
        self.assertEqual((lines,rows[0][:5]),(4,[3,1,4,1,2]))

    def test_macros(self):
        _,rows=cpp(b'#define API\nAPI int k(void){\n // nope\n return 2;\n}\n','c')
        self.assertEqual(rows[0][:5],[1,0,3,2,0])

    def test_go(self):
        lines,rows,_=read(b'package p\nfunc f(a int){ serve(a, {name: "item"}) }\n','go')
        self.assertEqual(rows[0][:5],[1,0,1,2,1])

    def test_rust(self):
        _,rows,_=read(b'unsafe extern "C" {\n safe fn f();\n}\nfn g(t:i32){if t>0 {f();}}','rust')
        self.assertEqual(rows[0][:5],[2,1,1,4,1])

    def test_ts(self):
        code=b'export type * from "elsewhere"\nfunction g(x: number) { if(x) return 1; return 0 }'
        self.assertEqual(read(code,'ts')[1][0][:5],[2,1,1,2,1])
        with self.assertRaises(ValueError):
            read(b'export type * from', 'ts')

    def test_inferred_literals(self):
        text=b'package q\nfunc get(q *S) M { q.Values = {}\nreturn {} }'
        rows=read(text,'go')[1]
        self.assertEqual(rows[0][:5],[1,0,2,2,1])

    def test_flow(self):
        text=b'// @flow\nexport function test(a: ?string): string { if(a) return a; return "" }'
        self.assertEqual(read(text,'js')[1][0][:5],[2,1,1,2,1])
        with self.assertRaises(ValueError):
            read(b'export function test(a: ?string): string {','js')
