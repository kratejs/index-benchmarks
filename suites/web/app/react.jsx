export default function App({user=0}){
  const [current,setCurrent]=useState({model:initial(),revision:0})
  const [ready,setReady]=useState(false)
  useEffect(()=>{
    function restore(){setCurrent(restored())}
    restore()
    setReady(true)
    window.addEventListener('popstate',restore)
    return ()=>window.removeEventListener('popstate',restore)
  },[])
  function act(name){setCurrent(transition(current,name))}
  const state=project(current)
  return <main>
    <h1>__TITLE__</h1>
    __USER__
    __EDITOR__
    <div className="controls">__BUTTONS__</div>
    <output id="result" data-rev={current.revision}>{state.summary}</output>
    <p id="detail">{state.detail}</p>
    {ready&&<span id="ready">Ready</span>}
    __LIST__
  </main>
}
