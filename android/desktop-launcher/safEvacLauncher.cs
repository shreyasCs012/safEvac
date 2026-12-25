using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;

internal static class SafEvacLauncher
{
    private const string AppUrl = "https://safevac-ui.vercel.app/?mode=app";
    private const string HealthUrl = "http://127.0.0.1:8010/api/health";
    private const string BackendDir = @"C:\Users\shara\OneDrive\Attachments\Documents\ChatGPT\safevac 1\safEvac\backend";
    private const string PythonExe = @"C:\Users\shara\AppData\Local\Python\pythoncore-3.14-64\python.exe";

    [STAThread]
    private static void Main()
    {
        EnsureLocalBackendRunning();
        LaunchStandaloneAppWindow();
    }

    private static bool IsBackendHealthy()
    {
        try
        {
            var req = (HttpWebRequest)WebRequest.Create(HealthUrl);
            req.Timeout = 900;
            req.ReadWriteTimeout = 900;
            using (var resp = (HttpWebResponse)req.GetResponse())
            {
                return resp.StatusCode == HttpStatusCode.OK;
            }
        }
        catch
        {
            return false;
        }
    }

    private static void EnsureLocalBackendRunning()
    {
        if (IsBackendHealthy())
        {
            return;
        }
        if (!File.Exists(PythonExe) || !Directory.Exists(BackendDir))
        {
            return;
        }
        try
        {
            var psi = new ProcessStartInfo
            {
                FileName = PythonExe,
                Arguments = "-m uvicorn app.main:app --host 127.0.0.1 --port 8010",
                WorkingDirectory = BackendDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };
            Process.Start(psi);

            for (int i = 0; i < 8; i++)
            {
                Thread.Sleep(500);
                if (IsBackendHealthy())
                {
                    break;
                }
            }
        }
        catch
        {
            // Ignore backend auto-start errors and still open the UI.
        }
    }

    private static void LaunchStandaloneAppWindow()
    {
        string[] candidates = new[]
        {
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Google\Chrome\Application\chrome.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Google\Chrome\Application\chrome.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Google\Chrome\Application\chrome.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Microsoft\Edge\Application\msedge.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Microsoft\Edge\Application\msedge.exe")
        };

        foreach (var browser in candidates)
        {
            if (File.Exists(browser))
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = browser,
                    Arguments = "--app=" + AppUrl + " --window-size=1280,820",
                    UseShellExecute = false
                });
                return;
            }
        }

        Process.Start(new ProcessStartInfo
        {
            FileName = AppUrl,
            UseShellExecute = true
        });
    }
}
