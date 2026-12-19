using Android.App;
using Android.Content;
using Android.Content.PM;
using Android.Graphics;
using Android.OS;
using Android.Views;
using Android.Widget;
using ZXing;
using ZXing.Common;
using Camera = Android.Hardware.Camera;

namespace GuardianStar.Family;

internal static class PairQr
{
    private static BarcodeReaderGeneric Reader() => new()
    {
        Options = new DecodingOptions { PossibleFormats = [BarcodeFormat.QR_CODE], TryHarder = true }
    };

    public static string? Frame(byte[] pixels, int w, int h) =>
        Reader().Decode(new PlanarYUVLuminanceSource(pixels, w, h, 0, 0, w, h, false))?.Text;

    public static string? Image(ContentResolver resolver, Android.Net.Uri uri)
    {
        using var opt = new BitmapFactory.Options { InJustDecodeBounds = true };
        using (var stream = resolver.OpenInputStream(uri))
            BitmapFactory.DecodeStream(stream!, null, opt);
        opt.InJustDecodeBounds = false;
        opt.InSampleSize = 1;
        while (Math.Max(opt.OutHeight, opt.OutWidth) / opt.InSampleSize > 1800) opt.InSampleSize *= 2;
        using var source = resolver.OpenInputStream(uri);
        using var bitmap = BitmapFactory.DecodeStream(source!, null, opt);
        if (bitmap is null) return null;
        int w = bitmap.Width, h = bitmap.Height;
        var colors = new int[w * h];
        bitmap.GetPixels(colors, 0, w, 0, 0, w, h);
        var grey = new byte[colors.Length];
        for (int i = 0; i < grey.Length; i++) grey[i] = (byte)(colors[i] >> 8);
        return Frame(grey, w, h);
    }
}

#pragma warning disable CS0618, CA1422
[Activity(Label = "扫码绑定", Exported = false, ScreenOrientation = ScreenOrientation.Portrait)]
public sealed class PairActivity : Activity, ISurfaceHolderCallback, Camera.IPreviewCallback
{
    private Camera? camera;
    private ISurfaceHolder? surface;
    private TextView hint = null!;
    private long next;
    private int width, height;
    private bool active;

    protected override void OnCreate(Bundle? savedInstanceState)
    {
        base.OnCreate(savedInstanceState);
        var panel = new LinearLayout(this) { Orientation = Android.Widget.Orientation.Vertical };
        hint = new TextView(this) { Text = "将守护星绑定二维码放入取景框", TextSize = 20, Gravity = GravityFlags.Center };
        hint.SetPadding(16, 42, 16, 42);
        panel.AddView(hint);
        var preview = new SurfaceView(this);
        preview.Holder!.AddCallback(this);
        panel.AddView(preview, new LinearLayout.LayoutParams(-1, 0, 1f));
        var back = new Button(this) { Text = "返回" };
        back.Click += (_, _) => Finish();
        panel.AddView(back);
        SetContentView(panel);
    }

    public void SurfaceCreated(ISurfaceHolder holder) { surface = holder; StartPreview(); }
    public void SurfaceChanged(ISurfaceHolder holder, Android.Graphics.Format format, int width, int height) { }
    public void SurfaceDestroyed(ISurfaceHolder holder) { surface = null; ReleaseCamera(); }
    protected override void OnResume() { base.OnResume(); active = true; StartPreview(); }
    protected override void OnPause() { active = false; ReleaseCamera(); base.OnPause(); }

    private void StartPreview()
    {
        if (surface is null || !active || camera is not null) return;
        try
        {
            camera = Camera.Open() ?? throw new InvalidOperationException();
            var p = camera.GetParameters()!;
            var size = p.SupportedPreviewSizes!.OrderBy(s => Math.Abs(s.Width - 960)).First();
            width = size.Width;
            height = size.Height;
            p.SetPreviewSize(width, height);
            p.PreviewFormat = ImageFormatType.Nv21;
            if (p.SupportedFocusModes?.Contains("continuous-picture") == true)
                p.FocusMode = "continuous-picture";
            camera.SetParameters(p);
            camera.SetDisplayOrientation(90);
            camera.SetPreviewDisplay(surface);
            camera.SetPreviewCallback(this);
            camera.StartPreview();
        }
        catch
        {
            ReleaseCamera();
            hint.Text = "无法打开相机，请返回后从相册识别二维码。";
        }
    }

    private void ReleaseCamera()
    {
        camera?.SetPreviewCallback(null);
        camera?.Release();
        camera?.Dispose();
        camera = null;
    }

    public void OnPreviewFrame(byte[]? data, Camera? sender)
    {
        if (data is null || !active || System.Environment.TickCount64 < next || data.Length < width * height) return;
        next = System.Environment.TickCount64 + 350;
        string? code;
        try { code = PairQr.Frame(data, width, height); }
        catch { return; }
        if (code is null) return;
        active = false;
        SetResult(Android.App.Result.Ok, new Intent().PutExtra("pair", code));
        Finish();
    }
}
#pragma warning restore CS0618, CA1422
