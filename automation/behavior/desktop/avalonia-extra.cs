using System.Globalization;
using System.Reflection;
using System.Resources;
using System.Text.Json;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.Presenters;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Headless;
using Avalonia.Input;
using Avalonia.Input.TextInput;
using Avalonia.Themes.Fluent;
using Avalonia.Media;
using Avalonia.Threading;
using Avalonia.VisualTree;

public class TestApp:Application{
    static bool started=false,stopped=false;
    static Dictionary<string,bool> results=new();
    public override void OnFrameworkInitializationCompleted(){
        if (ApplicationLifetime is not IClassicDesktopStyleApplicationLifetime desktop) throw new InvalidOperationException("Desktop lifetime required");
        desktop.Startup+=(_,_)=>started=true;
        desktop.Exit+=(_,_)=>stopped=true;
        Styles.Add(new FluentTheme());
        var input=new TextBox{Height=44};
        var caption=new TextBlock{Text="Caption",Height=36};
        var layout=new StackPanel{Children={input,caption}};
        var win=new Window{Width=300,Height=190,Content=layout};
        desktop.MainWindow=win;
        Dispatcher.UIThread.Post(()=>{
            using var frame=win.CaptureRenderedFrame();
            input.Focus();
            win.KeyTextInput("desk");
            input.SelectionStart=1;
            input.SelectionEnd=3;
            win.KeyTextInput("ar");
            results["Text input"]=input.Text=="dark";
            input.Clear();
            var req=new TextInputMethodClientRequestedEventArgs{RoutedEvent=InputElement.TextInputMethodClientRequestedEvent};
            input.RaiseEvent(req);
            var presenter=input.GetVisualDescendants().OfType<TextPresenter>().First();
            req.Client?.SetPreeditText("kan",3);
            bool preedit=presenter.PreeditText=="kan"&&string.IsNullOrEmpty(input.Text);
            req.Client?.SetPreeditText(null,null);
            win.KeyTextInput("漢");
            results["IME composition"]=req.Client?.SupportsPreedit==true&&preedit&&input.Text=="漢";
            var dir=caption.FlowDirection;
            layout.FlowDirection=FlowDirection.RightToLeft;
            results["Right-to-left layout"]=dir==FlowDirection.LeftToRight&&caption.FlowDirection==FlowDirection.RightToLeft;
            var res=new ResourceManager("test.Strings",Assembly.GetExecutingAssembly());
            caption.Text=res.GetString("Save",new CultureInfo("en"));
            var first=caption.Text;
            caption.Text=res.GetString("Save",new CultureInfo("de"));
            results["Internationalization"]=first=="Save"&&caption.Text=="Speichern";
            desktop.Shutdown();
        },DispatcherPriority.Background);
        base.OnFrameworkInitializationCompleted();
    }
    [STAThread] public static void Main(){
        AppBuilder.Configure<TestApp>().UseSkia().UseHeadless(new AvaloniaHeadlessPlatformOptions{UseHeadlessDrawing=false}).StartWithClassicDesktopLifetime(Array.Empty<string>());
        results["Application lifecycle"]=started&&stopped;
        File.WriteAllText("trial.json",JsonSerializer.Serialize(results));
    }
}
