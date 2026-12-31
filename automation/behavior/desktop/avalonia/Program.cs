using System.Text.Json;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Headless;
using Avalonia.Input;
using Avalonia.Input.Platform;
using Avalonia.Themes.Fluent;
using Avalonia.Media;
using Avalonia.Media.Imaging;
using Avalonia.Threading;
using Avalonia.Styling;
using Avalonia.Automation.Peers;
using Avalonia.Platform.Storage;
using Avalonia.Animation;

class Program {
    static Dictionary<string,object> rows = new();
    static Dictionary<string,List<string>> values = new();
    static void Probe(string name, string scenario, string expected, object? actual) {
        if (!values.ContainsKey(name)) {
            values[name] = new();
            rows[name] = new { id="avalonia", track="native", name, version="12.2.2",
                scenario="Avalonia.Headless with Skia. " + scenario, expected, actual=values[name] };
        }
        values[name].Add(actual?.ToString() ?? "(none)");
    }
    static void Drain(Func<bool> ready) {
        for(int i=0; i<150 && !ready(); i++){
            Thread.Sleep(5);
            Dispatcher.UIThread.RunJobs();
            AvaloniaHeadlessPlatform.ForceRenderTimerTick();
        }
    }
    static void Trial() {
        var input=new TextBox { Height=42 };
        var toggle=new ToggleSwitch { Height=42 };
        var button=new Button { Content="Save" };
        var list=new ListBox { Height=108, ItemsSource=Enumerable.Range(0,1000).Select(i=>"Row "+i).ToArray() };
        var scroll=new ScrollViewer { Height=40, Content=new Border{ Height=500 } };
        var panel=new StackPanel { Children={input,toggle,button,list,scroll} };
        var w=new Window { Width=320, Height=320, Content=panel, Background=Brushes.Green };
        w.Show();
        using var frame=w.CaptureRenderedFrame()!;
        Probe("Headless testing","Show a window and measure the text box without a visible desktop.","True",w.IsVisible && input.Bounds.Height==42);
        Probe("Screenshot automation","Capture the displayed frame and inspect its pixel dimensions.","320x320",$"{frame.PixelSize.Width}x{frame.PixelSize.Height}");
        using var stream=new MemoryStream();
        frame.Save(stream,PngBitmapEncoderOptions.Default);
        stream.Position=0;
        using var decoded=new Bitmap(stream);
        var image=new Image { Source=decoded, Width=24, Height=24 };
        panel.Children.Add(image);
        w.UpdateLayout();
        Probe("Images","Load a PNG into Image, measure it and verify the source dimensions.","True",decoded.PixelSize.Width==320 && image.Bounds.Width==24);
        var peer=ControlAutomationPeer.CreatePeerForElement(button)!;
        Probe("Accessible roles","Query a Save button through its automation peer. No screen reader launched.","Button Save",$"{peer.GetAutomationControlType()} {peer.GetName()}");
        toggle.Focus();
        var old=toggle.IsFocused;
        input.Focus();
        Probe("Focus management","Move keyboard focus from the switch to a text box.","True",old && input.IsFocused && !toggle.IsFocused);
        var keys=new List<string>();
        input.KeyDown+=(_,a)=>keys.Add("down "+a.Key);
        input.KeyUp+=(_,a)=>keys.Add("up "+a.Key);
        w.KeyPressQwerty(PhysicalKey.A,RawInputModifiers.None);
        w.KeyTextInput("a");
        w.KeyReleaseQwerty(PhysicalKey.A,RawInputModifiers.None);
        Probe("Keyboard events","Send a physical A press and release to the focused control.","down A,up A",string.Join(",",keys));
        Probe("UI testing","Send text with the headless input helpers and inspect the text box. No xUnit runner used.","a",input.Text);
        var pt=toggle.TranslatePoint(new Point(15,21),w)!.Value;
        w.MouseMove(pt);
        w.MouseDown(pt,MouseButton.Left);
        w.MouseUp(pt,MouseButton.Left);
        Probe("Switch controls","Click the switch and read its checked state.","True",toggle.IsChecked);
        string? dropped=null;
        DragDrop.SetAllowDrop(button,true);
        DragDrop.AddDragOverHandler(button,(_,e)=>e.DragEffects=DragDropEffects.Copy);
        DragDrop.AddDropHandler(button,(_,e)=>dropped=e.DataTransfer.TryGetText());
        var data=new DataTransfer();
        data.Add(DataTransferItem.CreateText("message"));
        var dropPoint=button.TranslatePoint(new Point(10,10),w)!.Value;
        foreach(var kind in new[]{Avalonia.Input.Raw.RawDragEventType.DragEnter,Avalonia.Input.Raw.RawDragEventType.DragOver,Avalonia.Input.Raw.RawDragEventType.Drop})
            w.DragDrop(dropPoint,kind,data,DragDropEffects.Copy,RawInputModifiers.None);
        Probe("Drag and drop","Send simulated drag enter, over and drop events to a button. Read the transferred text.","message",dropped);
        var n=list.GetRealizedContainers().Count();
        list.ScrollIntoView(999);
        using var f=w.CaptureRenderedFrame();
        Probe("Virtualized lists","Scroll to row 999 and check that earlier rows were recycled and only a subset of the list was created.","True",n>0 && n<100 && list.ContainerFromIndex(999)!=null && list.ContainerFromIndex(0)==null);
        scroll.Offset=new Vector(0,60);
        w.UpdateLayout();
        Probe("Scroll views","Set the vertical offset in a constrained scroll viewer.","60",scroll.Offset.Y);
        w.Clipboard!.SetTextAsync("Text "+n).GetAwaiter().GetResult();
        Probe("Clipboard access","Write and read text on the headless clipboard.","True",w.Clipboard!.TryGetTextAsync().GetAwaiter().GetResult()=="Text "+n);
        w.RequestedThemeVariant=ThemeVariant.Light;
        var light=button.ActualThemeVariant;
        w.RequestedThemeVariant=ThemeVariant.Dark;
        Probe("Dark theme","Change the window theme and read the child button’s inherited theme.","True",light==ThemeVariant.Light && button.ActualThemeVariant==ThemeVariant.Dark);
        var other=new Window { Width=245,Height=150 };
        other.Show();
        bool both=w.IsVisible && other.IsVisible;
        other.Hide();
        Probe("Multiple windows","Show two windows, then hide the second and verify the first stays open.","True",both && w.IsVisible && !other.IsVisible);
        other.Close();
        w.Width=355;
        using var resized=w.CaptureRenderedFrame();
        Probe("Window management","Resize a shown headless window and inspect its logical client width.","355",w.ClientSize.Width);
        w.SetRenderScaling(2);
        using var scaled=w.CaptureRenderedFrame();
        Probe("High DPI","Set a simulated 2× scale and verify the physical frame. No monitor transition tested.","True",w.RenderScaling==2 && scaled!.PixelSize.Width==2*w.ClientSize.Width);
        bool fired=false, delivered=false;
        var timer=new DispatcherTimer { Interval=TimeSpan.FromMilliseconds(12) };
        timer.Tick+=(_,_)=>{fired=Dispatcher.UIThread.CheckAccess();timer.Stop();};
        timer.Start();
        Task.Run(()=>{ var worker=!Dispatcher.UIThread.CheckAccess();Dispatcher.UIThread.Post(()=>{button.Content="Done";delivered=worker && Dispatcher.UIThread.CheckAccess();}); });
        Drain(()=>fired && delivered);
        Probe("UI timers","Wait for a dispatcher timer and check its thread.","True",fired);
        Probe("Background tasks","Post a button update from a worker thread to the UI dispatcher.","True",delivered && Equals(button.Content,"Done"));
        timer.Stop();
        var dest=Path.Combine(Path.GetTempPath(),Guid.NewGuid()+".txt");
        try {
            File.WriteAllText(dest,"Avalonia");
            var file=w.StorageProvider.TryGetFileFromPathAsync(new Uri(dest)).GetAwaiter().GetResult();
            using var reader=file==null ? null : new StreamReader(file.OpenReadAsync().GetAwaiter().GetResult());
            Probe("File system API","Open a temporary text file through the headless storage provider and read the contents.","Avalonia",reader?.ReadToEnd());
        } finally { File.Delete(dest); }
        button.Transitions = new Transitions {
            new DoubleTransition {Property=Visual.OpacityProperty,Duration=TimeSpan.FromMilliseconds(120)}
        };
        button.Opacity=0;
        bool halfway=false;
        Drain(()=>{halfway|=button.Opacity>0 && button.Opacity<1;return button.Opacity==0;});
        Probe("Animation","Start an opacity transition and observe both an intermediate value and the final opacity.","True",halfway && button.Opacity==0);
        w.Close();
    }
    [STAThread] static void Main(){
        AppBuilder.Configure<Application>().UseSkia().UseHeadless(new AvaloniaHeadlessPlatformOptions {UseHeadlessDrawing=false}).SetupWithoutStarting();
        Application.Current!.Styles.Add(new FluentTheme());
        Trial();
        Trial();
        File.WriteAllText(Environment.GetEnvironmentVariable("CHECKS_OUT")!, JsonSerializer.Serialize(rows.Values,new JsonSerializerOptions{WriteIndented=true})+"\n");
    }
}
