#!/bin/bash
source display.sh
echo 'export component Demo inherits Window { width:600px;height:400px;background:#20b070; }' > demo.slint
npm i --no-audit --no-fund slint-ui@1.19.1
echo "import * as slint from 'slint-ui'; let ui=slint.loadFile('demo.slint');let app=new ui.Demo();await app.run();" > app.mjs
probe slint 1.19.1 node app.mjs
