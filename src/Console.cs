using System;
using System.IO;

internal static class Program
{
    static int Run(string action, string path)
    {
        string decoder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
            @"Blackmagic Design\DaVinci Resolve\Support\plugins\CFHDDecoder64.dll");
        try
        {
            Console.WriteLine("\nTarget: " + Path.GetFullPath(path));
            if (action != "check")
            {
                Console.WriteLine("Save projects, close Resolve and stop updates first.");
                Console.WriteLine(action == "apply"
                    ? "This modifies Resolve.exe for ALL projects and invalidates its vendor signature.\nA verified original is kept as Resolve.exe.bak."
                    : "This replaces the patched Resolve.exe with the verified original backup.");
                string confirm = action.ToUpperInvariant();
                Console.Write("Type " + confirm + " to continue, or press Enter to cancel: ");
                if (Console.IsInputRedirected || Console.ReadLine() != confirm)
                {
                    Console.WriteLine("Cancelled. No changes.");
                    return 3;
                }
            }
            Console.WriteLine("Verifying files. This can take a minute...");
            Console.WriteLine(Patch.Run(action, path, decoder));
            if (action == "apply")
                Console.WriteLine("Test a project copy with Inspector compensation removed. Check a short render.");
            return 0;
        }
        catch (UnauthorizedAccessException)
        {
            Console.Error.WriteLine("Access denied. For writes, right-click Start.cmd and choose Run as administrator.");
        }
        catch (Exception e) { Console.Error.WriteLine("Stopped: " + e.Message); }
        return 1;
    }

    static int Main(string[] args)
    {
        Console.WriteLine("CineForm RAW orientation | Unofficial | Resolve Studio 21.2.1.7 | Windows x64");
        if (args.Length > 0)
        {
            if (args.Length <= 2 && (args[0] == "--check" || args[0] == "--apply" || args[0] == "--restore"))
                return Run(args[0].Substring(2), args.Length == 2 ? args[1] : Patch.DefaultPath);
            Console.WriteLine("Orientation.exe --check|--apply|--restore [path to Resolve.exe]");
            return args.Length == 1 && args[0] == "--help" ? 0 : 2;
        }

        string path = Patch.DefaultPath;
        int result = Run("check", path);
        while (true)
        {
            Console.WriteLine("\n[C] Check   [P] Choose path   [A] Apply   [R] Restore   [Enter] Exit");
            Console.Write("> ");
            string key = Console.ReadLine();
            if (String.IsNullOrWhiteSpace(key)) return result;
            switch (key.Trim().ToUpperInvariant())
            {
                case "P":
                    Console.Write("Full path to Resolve.exe (paste or drag file here): ");
                    string input = Console.ReadLine();
                    if (String.IsNullOrWhiteSpace(input)) continue;
                    path = input.Trim().Trim('"');
                    result = Run("check", path);
                    break;
                case "C": result = Run("check", path); break;
                case "A": result = Run("apply", path); break;
                case "R": result = Run("restore", path); break;
                default: Console.WriteLine("Choose C, P, A or R."); break;
            }
        }
    }
}
