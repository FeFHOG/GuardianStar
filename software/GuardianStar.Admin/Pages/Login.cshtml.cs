using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;

public class LoginModel(IConfiguration config) : PageModel
{
    public bool Failed { get; private set; }
    public async Task<IActionResult> OnPostAsync(string password)
    {
        static byte[] Hash(string s) => SHA256.HashData(Encoding.UTF8.GetBytes(s));
        if (!CryptographicOperations.FixedTimeEquals(Hash(config["AdminPassword"]!), Hash(password ?? "")))
        {
            Failed = true;
            return Page();
        }
        var identity = new ClaimsIdentity([new Claim(ClaimTypes.Name, "admin")], CookieAuthenticationDefaults.AuthenticationScheme);
        await HttpContext.SignInAsync(new ClaimsPrincipal(identity));
        return RedirectToPage("/Index");
    }
}
