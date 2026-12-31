import assert from 'node:assert/strict'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { launch, poll } from './driver.mjs'

if (process.platform !== 'linux' || process.env.RUNNER_ENVIRONMENT !== 'github-hosted' || !process.env.DISPLAY)
  throw new Error('For hosted Linux CI on an isolated display')
const app = await launch()
const page = app.page()
const data = {}
async function test(key,fn) {
  try {
    await fn()
    data[key] = 'assertions passed'
  } catch (error) {
    console.error(error,app.logs().slice(-10))
    data[key] = 'assertion failed'
  }
  writeFileSync('trial.json',JSON.stringify(data))
}
try {
  const trace=app.logs().find(line=>line.includes(process.env.SELECTION))
  assert.ok(trace,app.logs().slice(-10).join('\n'))
  console.log(trace)
  await test('UI testing',async()=>{
    await page.waitFor('#write')
    await page.evaluate(()=> {
      document.getElementById('write').addEventListener('click',()=>{
        document.getElementById('out').textContent = document.getElementById('entry').value
      })
      return true
    })
    await page.fill('#entry','sample')
    await page.click('#write')
    assert.equal(await page.text('#out'),'sample')
    await page.call('krate/kv.set','saved','sample')
    assert.equal(await page.call('krate/kv.get','saved'),'sample')
    await assert.rejects(page.screenshot(),/page\.screenshot\(\) is not available yet/)
  })
  await test('Open external URLs',async()=>{
    const url='https://example.invalid/local'
    await page.call('krate/os.openExternal',url)
    await poll(()=>existsSync(process.env.OPENED_URL) && readFileSync(process.env.OPENED_URL,'utf8')===url)
    await assert.rejects(page.call('krate/os.openExternal','file:///tmp/local.txt'),e=>e.code==='bad_args')
    assert.equal(readFileSync(process.env.OPENED_URL,'utf8'),url)
  })
} finally {
  await app.close()
}
