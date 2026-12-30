let current=$state.raw({model:initial(),revision:0})
let ready=$state(false)
const state=$derived(project(current))
onMount(()=>{
  function restore(){current=restored()}
  restore()
  ready=true
  window.addEventListener('popstate',restore)
  return ()=>window.removeEventListener('popstate',restore)
})
function act(name){current=transition(current,name)}
</script>
<main>
  <h1>__TITLE__</h1>
  __USER__
  __EDITOR__
  <div class="controls">__BUTTONS__</div>
  <output id="result" data-rev={current.revision}>{state.summary}</output>
  <p id="detail">{state.detail}</p>
  {#if ready}<span id="ready">Ready</span>{/if}
  __LIST__
</main>
