import {mkdirSync,writeFileSync} from 'node:fs'
mkdirSync('dist',{recursive:true})
writeFileSync('dist/index.html','<!doctype html><title>Inventory</title><button>Read</button>')
