using System;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;

internal static class Patch
{
    internal static readonly string DefaultPath = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
        @"Blackmagic Design\DaVinci Resolve\Resolve.exe");

    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    static void Regular(string path)
    {
        var attr = File.GetAttributes(path);
        Require((attr & (FileAttributes.Directory | FileAttributes.ReparsePoint)) == 0,
                "Directories and links are unsupported. " + path);
    }

    internal static string Digest(Stream s)
    {
        s.Position = 0;
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
    }

    static string Identify(string path)
    {
        Regular(path);
        using (var s = File.OpenRead(path))
        {
            Require(s.Length == Recipe.Size, "Unexpected file size. Only Studio 21.2.1.7 is supported.\n" + path);
            string hash = Digest(s);
            Require(hash == Recipe.Original || hash == Recipe.Fixed, "Unrecognized file. Unsupported build or changed file. Do not force an edit.\n" + path + "\nSHA-256  " + hash);
            Recipe.Sites(s, hash == Recipe.Fixed, false);
            return hash;
        }
    }

    static bool Backup(string path)
    {
        try { File.GetAttributes(path); }
        catch (FileNotFoundException) { return false; }
        try
        {
            Require(Identify(path) == Recipe.Original, "Expected the signed original image.");
        }
        catch (InvalidDataException e)
        {
            throw new InvalidDataException("Conflicting Resolve.exe.bak. Keep the file and stop. " + e.Message, e);
        }
        return true;
    }

    static void CheckDecoder(string path)
    {
        Regular(path);
        using (var s = File.OpenRead(path))
            Require(Digest(s) == Recipe.Decoder, "The CineForm decoder differs from the tested build.");
    }

    static void Idle()
    {
        var running = Process.GetProcessesByName("Resolve");
        foreach (var process in running) process.Dispose();
        Require(running.Length == 0, "Save your work and exit all Resolve instances first.");
    }

    internal static string Run(string action, string file, string decoder)
    {
        string path = Path.GetFullPath(file);
        Require(String.Equals(Path.GetFileName(path), "Resolve.exe", StringComparison.OrdinalIgnoreCase),
                "Choose Resolve.exe, not the backup or a shortcut.");
        Require(!path.StartsWith(@"\\") && path.LastIndexOf(':') == 1, "Choose a local drive.");
        var drive = new DriveInfo(Path.GetPathRoot(path));
        Require(drive.DriveType == DriveType.Fixed, "Choose a local fixed drive.");
        for (var dir = new DirectoryInfo(Path.GetDirectoryName(path)); dir != null; dir = dir.Parent)
            Require((dir.Attributes & FileAttributes.ReparsePoint) == 0, "Redirected directories are unsupported.");
        string bak = path + ".bak";
        bool apply = action == "apply";
        Require(apply || action == "restore" || action == "check", "Unknown operation.");
        if (action != "check") Idle();
        string originalState = Identify(path);
        bool pristine = originalState == Recipe.Original;
        bool backed = Backup(bak);
        if (action == "check")
        {
            string status = (pristine ? "Original" : "Patched") + " / SHA-256 " + originalState +
                "\nBackup: " + (backed ? "verified" : "absent");
            if (!pristine && !backed)
                throw new InvalidDataException(status + "\nUse the official installer to recover the original.");
            try { CheckDecoder(decoder); }
            catch (Exception e)
            {
                throw new InvalidDataException(status + "\nDecoder check failed. " + e.Message +
                    (pristine ? "" : "\nRestore is still available with the verified backup."));
            }
            return status + "\nDecoder: verified\n" + (pristine ? "Eligible to apply." : "Already fixed. Restore is available.");
        }
        Require(pristine == apply, apply ? "Already patched." : "Already original.");
        if (apply) CheckDecoder(decoder);
        else Require(backed, "No verified Resolve.exe.bak found. Use the original installer.");
        Require(drive.AvailableFreeSpace > (backed ? 1 : 2) * Recipe.Size + 16777216L,
                "Insufficient space. Free at least 1.5 GB on the Resolve drive.");
        string temp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        string expected = apply ? Recipe.Fixed : Recipe.Original;
        bool owned = false, replacing = false;
        try
        {
            if (!backed)
            {
                File.Copy(path, temp, false);
                owned = true;
                Require(Identify(temp) == Recipe.Original, "Backup verification failed.");
                File.Move(temp, bak); // never overwrite another backup
                owned = false;
            }
            using (var src = File.OpenRead(bak))
            using (var dst = new FileStream(temp, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None))
            {
                owned = true;
                src.CopyTo(dst);
                Require(dst.Length == Recipe.Size && Digest(dst) == Recipe.Original, "Staged file verification failed.");
                Recipe.Sites(dst, false, apply);
                dst.Flush(true);
                Require(Digest(dst) == expected, "Output verification failed. No replacement made.");
            }
            Require(Backup(bak) && Identify(path) == originalState, "Files changed during the operation.");
            if (apply) CheckDecoder(decoder);
            Idle();
            replacing = true;
            File.Replace(temp, path, null);
            owned = false;
            Require(Identify(path) == expected && Backup(bak), "Verification failed after replacement. Do not launch Resolve.");
            return (apply ? "Patch applied" : "Original restored") + " - SHA-256 verified\nBackup retained at " + bak;
        }
        catch (Exception e)
        {
            if (replacing) throw new IOException("Replacement could not be verified. Do not launch Resolve. " +
                "Check status and use the official installer if needed. " + e.Message, e);
            throw;
        }
        finally { if (owned) File.Delete(temp); }
    }
}
