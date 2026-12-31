"""Run a selected, exact, pinned subset of Krate's Rust suites, never real-display tests.
Shared shell results are reused for each applicable profile, not separate renderer runs."""
import json,os,re,subprocess,tempfile
from pathlib import Path
SHA='63d9ea1117201055b5e7b4374b80e627dddd43f1'
CPU='krate-native-cpu'; GPU='krate-native-gpui'; WEB='krate-webview'
allprofiles=(CPU,GPU,WEB)
both=(CPU,WEB)
rows=[];cases={}
def check(group,test,ids,name,scenario):
    key=(group,test)
    cases.setdefault(key,[])
    for id in ids:
        row=dict(id=id,track='native',name=name,version=SHA[:10],scenario=scenario,expected='assertions passed',actual=[])
        cases[key].append(row);rows.append(row)
def common(group,test,name,scenario,ids=allprofiles):
    check(group,test,ids,name,'Shared Krate component, no OS WebView or GPUI launch. '+scenario)
def render(test,name,scenario):
    check(('krate-native-renderer','it'),test,[CPU],name,'Krate native renderer with in-memory windows. '+scenario)
shell=('krate-shell','it');sdk=('krate-shell','lib');native=('krate-native','it')
common(shell,'sdk::files','File system API','Write and read binary bytes through the SDK with temporary storage.')
common(shell,'sdk::a_scope_narrows_one_window','Window permissions','Deny a database query in a restricted window and accept it in the main window.')
common(shell,'sdk::stored_values_keep_their_kind','Persistent settings','Set and retrieve typed key-value entries including bytes, a set and a date.')
common(shell,'sdk::a_transaction_is_all_or_nothing','SQLite client','Commit a transaction and confirm rollback on a uniqueness violation.')
common(shell,'scheme::a_stream_sends_its_values_and_ends_once','Host process messaging','Deliver three ordered host messages and a single end marker via the shell protocol.')
common(sdk,'sdk::crash::tests::reports_as_pages_see_them','Crash reporting','Write a synthetic crash report and read and delete it through SDK operations.')
common(sdk,'sdk::instance::tests::a_second_copy_hands_its_launch_over','Single instance','Pass arguments from later launches through the instance channel and reclaim it after shutdown.')
common(native,'updates::a_release_replaces_the_one_before_and_goes_back','Application updater','Use a loopback feed to apply and roll back a release in a temporary sample installation.')
common(native,'dev::edits_go_to_the_host_code_to_the_ui_or_to_both','Hot reload','Edit host code, TSX and CSS and inspect the dev rebuild targets and updated host bundle. No GUI refresh measured.')
common(native,'package::packages_for_windows','Windows installer','Package sample executables into MSIX and inspect archive structure and block map. No installation performed.')
common(native,'sign::with_tools::programs_for_windows_are_signed_before_they_are_packed','Code signing workflow','Verify executable and MSIX signing order with a stand-in signtool. No genuine certificate is used.')
common(native,'package::an_app_for_both_processors_of_macs','macOS application bundle','Assemble a universal application from sample binaries and verify its metadata and archive.',both)
common(native,'package::linux::a_debian_package','Linux packaging','Build and inspect a Debian package for a sample WebView app including its WebKit dependencies.',[WEB])
common(native,'package::linux::an_app_of_the_native_renderer_depends_on_what_its_shell_loads','Linux packaging','Check dependencies in generated Debian, RPM, Snap and Flatpak package data for the native renderer.',[CPU])
common(native,'package::linux::a_debian_package','Deep link handling','Check the generated Linux desktop entry registers a custom URL scheme. No OS activation tested.',[WEB])
common(native,'package::linux::a_debian_package','File associations','Inspect the generated package MIME declaration for a custom file extension. No installation performed.',[WEB])
render('compose::a_composition_is_told_as_in_a_browser','IME composition','Send preedit and commit events, then inspect text and composition event order.')
render('access::a_window_tells_only_who_listens','Accessible roles','Request the accessibility tree and verify its named roles and focus updates.')
render('pages::the_theme_of_the_system_reaches_the_pages','Dark theme','Simulate a system theme change and check CSS pixels and matchMedia.')
render('input::files_go_to_the_view_under_them','Drag and drop','Send a file drop and inspect the destination view, screen coordinates and accepted path.')
render('input::a_window_moves_only_under_a_press','Window management','Exercise drag and resize requests with and without a pointer press.')
render('input::a_divider_is_dragged_and_each_view_has_its_input','Split panes','Drag a split divider and inspect the resized view and its input routing.')
render('pages::a_dialog_of_a_page_holds_only_the_page_up','Multiple windows','Open a second window during a pending confirmation and check that the second page navigates.')
render('pages::a_page_is_copied_as_the_docs_theme_does_it','Clipboard access','Copy Markdown using the simulated clipboard. A failed fetch must preserve its previous contents.')
render('web::files_that_are_chosen_or_dropped_reach_the_input','File dialogs','Simulate picker responses to single and multiple file inputs and read the selected files. No OS picker opens.')
render('pages::text_is_found_and_the_page_zoomed_and_drawn','Page zoom','Apply twofold zoom and verify a 400-pixel viewport has 200 logical pixels.')
render('pages::text_is_found_and_the_page_zoomed_and_drawn','Find in page','Find three case-insensitive matches for cat and advance the active selection.')
render('pages::text_is_found_and_the_page_zoomed_and_drawn','Screenshot automation','Capture viewport and full page and verify their 400 by 300 and 400 by 952 dimensions.')
render('pages::a_document_is_drawn_before_its_deferred_scripts_run','Software rendering','Read a page pixel before and after a deferred script changes the background.')
check(('krate-soft','lib'),'blit::tests::parts_fill_their_areas_and_nothing_else',[CPU],'Software blitting','Run the CPU painter on a red and blue scene, then inspect clipped rectangles and untouched pixels.')
def run(source):
    env=dict(os.environ,CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0',KRATE_NATIVE_GUI='0',CARGO_TERM_COLOR='never')
    for k in ('KRATE_SHELL','KRATE_NATIVE_WINDOW','KRATE_NATIVE_RENDERER'):
        env.pop(k,None)
    for group in dict.fromkeys(key[0] for key in cases):
        crate,suite=group
        args=['cargo','test','--locked','-j3','-p',crate]+(['--lib'] if suite=='lib' else ['--test',suite])
        tests=[t for g,t in cases if g==group]
        for round in (1,2):
            print(crate,suite,round,flush=True)
            result=subprocess.run(args+['--','--exact','--test-threads=1']+tests,cwd=source,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,text=True,timeout=1500)
            print(result.stdout if result.returncode else result.stdout[result.stdout.rfind('running '):],flush=True)
            for t in tests:
                m=re.search('^test '+re.escape(t)+r' \.\.\. [ \t]*(?:(?!^test |^test result:).)*?\b(ok|FAILED|ignored)\s*$',result.stdout,re.M | re.S)
                actual=('assertions passed' if m[1]=='ok' and not result.returncode else ('suite failed' if m[1]=='ok' else m[1])) if m else 'test did not execute'
                for row in cases[group,t]:row['actual'].append(actual)
    Path(os.environ['CHECKS_OUT']).write_text(json.dumps(rows,indent=2)+'\n')
with tempfile.TemporaryDirectory() as d:
    target=Path(d)
    if 'KRATE_SOURCE_ARCHIVE' in os.environ:
        source=Path(os.environ['KRATE_SOURCE_ARCHIVE']).resolve()
        marker=subprocess.check_output(['git','get-tar-commit-id'],stdin=open(source,'rb'),text=True).strip()
        if marker!=SHA:raise ValueError('unexpected git archive revision')
        subprocess.run(['tar','-xf',source,'-C',target],check=True)
    else:
        for opts in [['init','-q'],['fetch','--depth=1','https://github.com/kratejs/krate.git',SHA],['checkout','-q','--detach','FETCH_HEAD']]:
            subprocess.run(['git',*opts],cwd=target,check=True)
        assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=target,text=True).strip()==SHA
    run(target)
