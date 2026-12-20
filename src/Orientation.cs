using System;
using System.IO;

// Only the exact Studio 21.2.1.7 Windows image. All positions are file offsets.
internal static class Recipe
{
    internal const long Size = 615467448;
    internal const string Original = "ac49954ae756b9c9e53f66fb207c477df16850deaf260365ae0f9c5a21ff459a";
    internal const string Fixed = "23515eff8f38101ac0373424bd3bcdadbba87c781333d921208b64ab84484658";
    internal const string Decoder = "d0790195a4b350e2dea1727c197d1c3dd7666765be4d083dc9791dcf10bd0554";
    const long Branch = 0x6b3a836, Body = 0x6b3a847;
    const int Length = 98;
    const string Before = "fb0afeaa9eea26eba0b92ac5ebb3f3089710ea4d7cb21491cf451152c1e103f9";
    const string After = "45b15725bb47be9c69193f6dba9472f7924622c8bd96ab5d860db98721de0d6d";

    // Reuse unchanged operations from the verified local input. The destination
    // has room for exactly 98 bytes. See docs/maintenance.md for assumptions.
    static byte[] Assemble(byte[] local)
    {
        var buffer = new byte[Length];
        using (var stream = new MemoryStream(buffer))
        using (var w = new BinaryWriter(stream))
        {
            w.Write(new byte[] {0x41, 0x8b, 0x9d}); w.Write(0x474); // save signed angle in EBX
            w.Write(local, 0, 7);                                  // source argument
            w.Write(new byte[] {0x4c, 0x89, 0xe9});                // destination = R13
            w.Write((byte)0xe8);
            w.Write(BitConverter.ToInt32(local, 11) - 7);         // same assignment, moved by 7
            w.Write(new byte[] {0x45, 0x85, 0xff, 0x75, 24});     // skip on failure
            w.Write(new byte[] {0x83, 0xfb, 0xff, 0x74, 19});     // skip unresolved -1
            w.Write(new byte[] {0x81, 0xbe}); w.Write(0xc0); w.Write(0x42595232);
            w.Write(new byte[] {0x75, 7});                        // BYR2 only
            w.Write(new byte[] {0x41, 0x89, 0x9d}); w.Write(0x474);
            w.Write(local, 15, 10);                               // common metadata
            w.Write((byte)0x48); w.Write(local, 25, 16);          // paired dimensions and v210 test
            w.Write(new byte[] {0x75, 11});
            w.Write((byte)0x49); w.Write(local, 44, 6);           // v210 native pair
            w.Write((byte)0x48); w.Write(local, 63, 3);           // v210 alternate pair
            w.Write((byte)0x49); w.Write(local, 67, 6);           // output pair
            if (stream.Position != Length) throw new InvalidDataException("Unexpected recipe length.");
        }
        return buffer;
    }

    internal static void Sites(Stream file, bool patched, bool write)
    {
        file.Position = Branch;
        int displacement = file.ReadByte();
        file.Position = Body;
        byte[] block = new BinaryReader(file).ReadBytes(Length);
        if (displacement != (patched ? 0x43 : 0x1f) || block.Length != Length ||
            Patch.Digest(new MemoryStream(block)) != (patched ? After : Before))
            throw new InvalidDataException("Unexpected orientation code. Stopping.");
        if (patched)
        {
            if (write) throw new InvalidDataException("Already patched.");
            return;
        }
        byte[] replacement = Assemble(block);
        if (Patch.Digest(new MemoryStream(replacement)) != After)
            throw new InvalidDataException("Local recipe verification failed.");
        if (!write) return;
        file.Position = Branch;
        file.WriteByte(0x43);
        file.Position = Body;
        file.Write(replacement, 0, Length);
    }
}
