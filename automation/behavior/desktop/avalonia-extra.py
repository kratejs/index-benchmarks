"""Extra Avalonia Headless desktop scenarios using the original locked project."""
import os
import subprocess
import json
from pathlib import Path
import shutil
import tempfile
tests={
 'Text input':'Replace selected text in a focused TextBox via key text input and inspect the result.',
 'IME composition':'Use the TextBox input method client to display uncommitted text, cancel the preedit and commit a character. No OS input method used.',
 'Right-to-left layout':'Set a panel to right-to-left flow and check that the nested text control inherits the new direction.',
 'Internationalization':'Load English and German ResX strings through .NET resources and verify the caption changes in an Avalonia control.',
 'Application lifecycle':'Start a headless desktop application and verify its startup and exit events around an explicit shutdown.'
}
base=Path(__file__).resolve().parent
rows={name:dict(id='avalonia',track='native',name=name,version='12.2.2',scenario='Avalonia.Headless. '+scope,expected='true',actual=[]) for name,scope in tests.items()}
with tempfile.TemporaryDirectory() as temp:
    d=Path(temp).resolve()
    for file in ('test.csproj','packages.lock.json'):
        shutil.copy(base/'avalonia'/file,d/file)
    shutil.copy(base/'avalonia-extra.cs',d/'Program.cs')
    for language,text in [('', 'Save'),('.de','Speichern')]:
        (d/f'Strings{language}.resx').write_text('<root><data name="Save"><value>'+text+'</value></data></root>')
    env=dict(os.environ,DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_GENERATE_ASPNET_CERTIFICATE='false')
    subprocess.run(['dotnet','restore','--locked-mode'],cwd=d,env=env,check=True)
    subprocess.run(['dotnet','build','--no-restore'],cwd=d,env=env,check=True)
    for i in range(2):
        subprocess.run(['dotnet','bin/Debug/net10.0/test.dll'],cwd=d,env=env,timeout=20,check=True)
        path=d/'trial.json'
        values=json.loads(path.read_text())
        for name,row in rows.items():
            row['actual'].append(str(values[name]).lower())
        path.unlink()
Path(os.environ['CHECKS_OUT']).write_text(json.dumps(list(rows.values()),indent=2)+'\n')
