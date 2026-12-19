using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace GuardianStar.Cloud;

internal sealed class Pairing(IConfiguration configuration)
{
    private readonly Lock gate = new();
    private readonly string path = Path.GetFullPath(configuration["StatePath"] ?? "state/guardianstar.json") + ".pair";
    private sealed record Ticket(byte[] Digest, long Expires);
    private static byte[] Digest(string code) => SHA256.HashData(Encoding.UTF8.GetBytes(code));

    public object Issue()
    {
        lock (gate)
        {
            var code = Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(24));
            var expires = DateTimeOffset.UtcNow.AddHours(24);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllBytes(path + ".new", JsonSerializer.SerializeToUtf8Bytes(new Ticket(Digest(code), expires.ToUnixTimeSeconds())));
            File.Move(path + ".new", path, true);
            return new { code, expires_at = expires };
        }
    }

    public bool Redeem(string? code)
    {
        if (code?.Length != 48) return false;
        lock (gate)
        {
            if (!File.Exists(path)) return false;
            var ticket = JsonSerializer.Deserialize<Ticket>(File.ReadAllBytes(path));
            if (ticket is null || ticket.Expires <= DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                || !CryptographicOperations.FixedTimeEquals(ticket.Digest, Digest(code))) return false;
            File.Delete(path);
            return true;
        }
    }
}

internal sealed record PairRequest(string? Code);
