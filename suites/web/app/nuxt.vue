const current=shallowRef({model:initial(),revision:0})
const ready=ref(false)
const state=computed(()=>project(current.value))
function restore(){current.value=restored()}
// The static router reinstates the original hash after mounting.
onNuxtReady(()=>{if(!current.value.revision && validHash())restore()})
onMounted(()=>{
  restore()
  ready.value=true
  window.addEventListener('popstate',restore)
})
onUnmounted(()=>window.removeEventListener('popstate',restore))
function act(name){current.value=transition(current.value,name)}
</script>
<template>
  <main>
    <h1>__TITLE__</h1>
    __USER__
    __EDITOR__
    <div class="controls">__BUTTONS__</div>
    <output id="result" :data-rev="current.revision">{{state.summary}}</output>
    <p id="detail">{{state.detail}}</p>
    <span id="ready" v-if="ready">Ready</span>
    __LIST__
  </main>
</template>
