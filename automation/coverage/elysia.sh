#!/bin/bash
set -eu
mkdir -p elysia
cd elysia
npm install --prefix . --no-audit --no-fund bun@1.5.0 elysia@1.4.34
cat > app.mjs <<'JS'
import {Elysia} from 'elysia';
new Elysia().get('/',()=>({title:'Index article', items:Array.from({length:20},(_,id)=>({id,active:true}))})).listen({hostname:'127.0.0.1',port:4173});
JS
node_modules/.bin/bun app.mjs &
pid=$!
trap 'kill "$pid" || true' EXIT
sleep 2
kill -0 "$pid"
cd ..
python3 -c "from httpcheck import check; check('elysia','1.4.34','Intel iMac, Bun 1.5.0. JSON route with 20 items.')"
