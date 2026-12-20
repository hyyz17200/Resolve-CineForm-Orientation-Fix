// Compile with src/Files.cs alone. No production recipe or application input.
using System;
using System.IO;
using System.Text;

internal static class Recipe
{
    internal const int Size = 8;
    static string Hash(string text)
    {
        return Patch.Digest(new MemoryStream(Encoding.ASCII.GetBytes(text)));
    }

    internal static readonly string Original = Hash("original");
    internal static readonly string Fixed = Hash("changed!");
    internal static readonly string Decoder = Hash("decoder");
    static bool damage;
    internal static void Sites(Stream s, bool patched, bool write)
    {
        if (write)
        {
            s.Position = 0;
            s.Write(Encoding.ASCII.GetBytes(damage ? "corrupt!" : "changed!"), 0, Size);
        }
    }

    static string host, backup, decoder;
    static int count;
    static void Expect(string action, bool success, string body, string copy)
    {
        bool ok = false;
        try { Patch.Run(action, host, decoder); ok = true; }
        catch (IOException) {}
        catch (InvalidDataException) {}
        if (success != ok || (File.Exists(host) ? File.ReadAllText(host) : null) != body ||
            (File.Exists(backup) ? File.ReadAllText(backup) : null) != copy ||
            Directory.GetFiles(Path.GetDirectoryName(host), "*.tmp").Length != 0)
            throw new Exception("Failed case " + (count+1) + " / " + action);
        count++;
    }

    static void Main()
    {
        string dir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "test " + Guid.NewGuid());
        Directory.CreateDirectory(dir);
        host = Path.Combine(dir, "Resolve.exe");
        backup = host + ".bak";
        decoder = Path.Combine(dir, "dummy.txt");
        try
        {
            Expect("check", false, null, null);
            File.WriteAllText(host, "short");
            Expect("apply", false, "short", null);
            File.WriteAllText(host, "original");
            Expect("check", false, "original", null);
            File.WriteAllText(decoder, "other");
            Expect("apply", false, "original", null);
            File.WriteAllText(decoder, "decoder");
            Expect("check", true, "original", null);
            Expect("restore", false, "original", null);
            File.WriteAllText(backup, "conflict");
            Expect("apply", false, "original", "conflict");
            File.Delete(backup);
            damage = true;
            Expect("apply", false, "original", "original");
            damage = false;
            File.Delete(backup);
            Expect("apply", true, "changed!", "original");
            Expect("check", true, "changed!", "original");
            Expect("apply", false, "changed!", "original");
            File.Delete(backup);
            Expect("restore", false, "changed!", null);
            File.WriteAllText(backup, "changed!");
            Expect("restore", false, "changed!", "changed!");
            File.WriteAllText(backup, "original");
            File.WriteAllText(decoder, "other");
            Expect("check", false, "changed!", "original");
            Expect("restore", true, "original", "original");
            File.WriteAllText(decoder, "decoder");
            Expect("apply", true, "changed!", "original");
            Expect("restore", true, "original", "original");
            File.WriteAllText(host, "unknown!");
            Expect("restore", false, "unknown!", "original");
            Expect("apply", false, "unknown!", "original");
            Console.WriteLine("PASS: {0} synthetic file tests", count);
        }
        finally
        {
            foreach (string file in new[] {host, backup, decoder}) File.Delete(file);
            Directory.Delete(dir);
        }
    }
}
