#!/usr/bin/env python3
"""dotnet_sink_fixture.py — v2.16.0 Y4/Y5 (dotnet-sink.sh B3 + dotnet-yapilandirma.sh B4) icin SAHTE + ANONIM ASP.NET fixture kurucusu.
`kirli` agacta her kimlik icin TAM BIR tetik AYRI dosyadadir (tetik satirina kanarya yorumu gomulu: icerik sizarsa cikti kanarya tasir); `temiz` agac yakin-iska
orneklerini tasir (yanlis-pozitif 0 beklenir); `bos` girdisiz agactir (ROOT var ama dosya yok) ve `yok` olmayan bir yoldur. Gercek site/sir/IP yok: alan `example.test`, kanarya `CANARY_*`.
Dosyalar LF yazilir. Yalniz standart kutuphane."""
import contextlib
import getpass
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calisma_yeri import gecici_dizin  # noqa: E402

SINK_KIMLIK = ("sqli-efcore", "sqli-sqlcommand", "xss-html-raw", "open-redirect", "authz-no-authorize", "authz-allowanonymous", "csrf-antiforgery", "cors-any-credentials",
               "jwt-validation-off", "deser-binaryformatter", "deser-typenamehandling", "xml-dtd", "process-start", "path-combine", "devexception-page", "swagger-prod",
               "mass-assignment", "classic-validaterequest", "classic-viewstatemac")
YAPI_KIMLIK = ("custom-errors-off", "compilation-debug", "trace-enabled", "http-errors-detailed", "machinekey-in-repo", "version-header", "extended-protection-off", "appsettings-secret",
               "ship-development-settings", "ship-pdb", "dataprotection-key")
KIMLIK = {"sink": SINK_KIMLIK, "yapi": YAPI_KIMLIK}
DOSYA_VAR = {"ship-development-settings", "ship-pdb", "dataprotection-key"}  # satir degil dosya yolu basan denetimler
DEGER_YAZILMAZ = {"machinekey-in-repo", "appsettings-secret"}  # cikti "(value not printed)" tasir
C = "CANARY_SINK_"

def _k(*satir):
    return "\n".join(satir) + "\n"

def _ctrl(govde, nitelik="[Authorize]"):
    return _k("using Microsoft.AspNetCore.Mvc;", nitelik, "public class DemoController : Controller", "{", *govde, "}")


# id -> (yol, icerik): her dosya yalniz kendi kimligini tetikler (capraz tetik 0 kapida olculur)
KIRLI_SINK = {
    "sqli-efcore": ("Data/EfRaw.cs", _k("using Microsoft.EntityFrameworkCore;", "public class EfRaw", "{", "    public List<User> Find(AppDb db, string name) =>", f"        db.Users.FromSqlRaw(\"SELECT * FROM Users WHERE Name = '\" + name + \"'\").ToList(); // {C}EF", "}")),
    "sqli-sqlcommand": ("Data/SqlDirect.cs", _k("using System.Data.SqlClient;", "public class SqlDirect", "{", "    public void Run(SqlConnection conn, string id)", "    {", f"        var cmd = new SqlCommand(\"SELECT Name FROM Users WHERE Id = \" + id, conn); // {C}SQLCMD", "        cmd.ExecuteReader();", "    }", "}")),
    "xss-html-raw": ("Views/Home/Raw.cshtml", _k("@model Demo.Page", f"<div>@Html.Raw(Model.Comment)</div> @* {C}XSS *@")),
    "open-redirect": ("Controllers/LoginController.cs", _ctrl(["    public IActionResult Done(string returnUrl)", "    {", f"        return Redirect(returnUrl); // {C}REDIRECT", "    }"])),
    "authz-no-authorize": ("Controllers/OpenController.cs", _k("using Microsoft.AspNetCore.Mvc;", f"public class OpenController : Controller // {C}NOAUTH", "{", "    public IActionResult Index() { return View(); }", "}")),
    "authz-allowanonymous": ("Controllers/AnonController.cs", _ctrl([f"    [AllowAnonymous] // {C}ANON", "    public IActionResult ExportAll() { return Json(_repo.GetAll()); }", "    // note", "    // note", "    // the Login page lives elsewhere (this word is 4 lines after the attribute: outside the 3-line window)"])),
    "csrf-antiforgery": ("Controllers/FormController.cs", _ctrl([f"    [HttpPost] // {C}CSRF", "    public IActionResult Save(Model m) { return Ok(); }"])),
    "cors-any-credentials": ("Startup/CorsSetup.cs", _k("public static class CorsSetup", "{", "    public static void Add(IServiceCollection s)", "    {", f"        s.AddCors(o => o.AddPolicy(\"p\", b => b.SetIsOriginAllowed(_ => true).AllowAnyHeader().AllowCredentials())); // {C}CORS", "    }", "}")),
    "jwt-validation-off": ("Startup/JwtSetup.cs", _k("public static class JwtSetup", "{", "    public static TokenValidationParameters Make() => new TokenValidationParameters", "    {", f"        ValidateLifetime = false, // {C}JWT", "        ValidateIssuerSigningKey = true,", "        ValidateIssuer = true,", "        ValidateAudience = true", "    };", "}")),
    "deser-binaryformatter": ("Services/Legacy.cs", _k("public class Legacy", "{", f"    private readonly object f = new BinaryFormatter(); // {C}BINFMT", "}")),
    "deser-typenamehandling": ("Services/JsonSetup.cs", _k("public class JsonSetup", "{", f"    public JsonSerializerSettings S = new JsonSerializerSettings {{ TypeNameHandling = TypeNameHandling.Auto }}; // {C}TYPENAME", "}")),
    "xml-dtd": ("Services/XmlLoad.cs", _k("public class XmlLoad", "{", f"    public XmlReaderSettings S = new XmlReaderSettings {{ DtdProcessing = DtdProcessing.Parse }}; // {C}DTD", "}")),
    "process-start": ("Services/Runner.cs", _k("public class Runner", "{", "    public void Ping(string host)", "    {", f"        Process.Start(\"cmd.exe\", \"/c ping \" + host); // {C}PROC", "    }", "}")),
    "path-combine": ("Services/FileStore.cs", _k("public class FileStore", "{", "    public string Map(string root, string fileName)", "    {", f"        var p = Path.Combine(root, fileName); // {C}PATH", "        return p;", "    }", "}")),
    "devexception-page": ("Program.cs", _k("var builder = WebApplication.CreateBuilder(args);", "var app = builder.Build();", f"app.UseDeveloperExceptionPage(); // {C}DEVEX", "app.Run();")),
    "swagger-prod": ("Startup/SwaggerSetup.cs", _k("// check IsDevelopment() before enabling this (5 lines above the call: outside the 4-line window)", "public static class SwaggerSetup", "{", "    public static void Use(WebApplication app)", "    {", f"        app.UseSwagger(); // {C}SWAGGER", "    }", "}")),
    "mass-assignment": ("Controllers/ProfileController.cs", _ctrl(["    public async Task<IActionResult> Edit(int id)", "    {", "        var user = await _db.Users.FindAsync(id);", f"        await TryUpdateModelAsync(user); // {C}MASS", "        return View(user);", "    }"])),
    "classic-validaterequest": ("Pages/Legacy.aspx", _k(f"<%@ Page Language=\"C#\" ValidateRequest=\"false\" %> <%-- {C}VALREQ --%>", "<html><body></body></html>")),
    "classic-viewstatemac": ("Pages/ViewState.aspx", _k(f"<%@ Page Language=\"C#\" EnableViewStateMac=\"false\" %> <%-- {C}VSMAC --%>", "<html><body></body></html>")),
}

TEMIZ_SINK = {
    "Data/EfSafe.cs": _k("public class EfSafe", "{", "    public List<User> A(AppDb db, int id) => db.Users.FromSqlInterpolated($\"SELECT * FROM Users WHERE Id = {id}\").ToList();", "    public List<User> B(AppDb db, int id) => db.Users.FromSqlRaw(\"SELECT * FROM Users WHERE Id = {0}\", id).ToList();", "}"),
    "Data/SqlSafe.cs": _k("public class SqlSafe", "{", "    public void Run(SqlConnection conn, string id)", "    {", "        var cmd = new SqlCommand(\"SELECT Name FROM Users WHERE Id = @id\", conn);", "        cmd.Parameters.AddWithValue(\"@id\", id);", "        cmd.CommandText = \"SELECT Name FROM Users WHERE Id = @id\";", "    }", "}"),
    "Views/Home/Safe.cshtml": _k("@model Demo.Page", "<div>@Html.Encode(Model.Comment)</div>", "<div>@Model.Title</div>"),
    "Controllers/SafeLoginController.cs": _ctrl(["    public IActionResult Done(string returnUrl)", "    {", "        if (Url.IsLocalUrl(returnUrl)) { return Redirect(returnUrl); }", "        return LocalRedirect(\"~/\");", "    }"]),
    "Controllers/RedirectConstController.cs": _ctrl(["    public IActionResult Go() { return Redirect(\"/home\"); }", "    public IActionResult Back() { return RedirectToAction(\"Index\"); }"]),
    "Controllers/AccountController.cs": _ctrl(["    [AllowAnonymous]", "    public IActionResult Login(string returnUrl) { return View(); }"]),
    "Controllers/SafeFormController.cs": _ctrl(["    [HttpPost]", "    [ValidateAntiForgeryToken]", "    public IActionResult Save(Model m) { return Ok(); }"]),
    "Startup/CorsSafe.cs": _k("public static class CorsSafe", "{", "    public static void Add(IServiceCollection s) =>", "        s.AddCors(o => o.AddPolicy(\"p\", b => b.WithOrigins(\"https://app.example.test\").AllowAnyHeader().AllowCredentials()));", "}"),
    "Startup/JwtSafe.cs": _k("public static class JwtSafe", "{", "    public static TokenValidationParameters Make() => new TokenValidationParameters", "    {", "        ValidateLifetime = true,", "        ValidateIssuerSigningKey = true,", "        RequireHttpsMetadata = true,", "        ValidateAudience = true", "    };", "}"),
    "Services/SafeJson.cs": _k("public class SafeJson", "{", "    public JsonSerializerSettings S = new JsonSerializerSettings { TypeNameHandling = TypeNameHandling.None };", "    public T Read<T>(string s) => System.Text.Json.JsonSerializer.Deserialize<T>(s);", "}"),
    "Services/SafeXml.cs": _k("public class SafeXml", "{", "    public XmlReaderSettings S = new XmlReaderSettings { DtdProcessing = DtdProcessing.Prohibit, XmlResolver = null };", "}"),
    "Services/SafeRunner.cs": _k("public class SafeRunner", "{", "    public void Ip() { Process.Start(\"ipconfig.exe\", \"/all\"); }", "}"),
    "Services/SafePath.cs": _k("public class SafePath", "{", "    private readonly IWebHostEnvironment _env;", "    public string A() => Path.Combine(\"App_Data\", \"report.txt\");", "    public string B() => Path.Combine(_env.WebRootPath, \"static\", \"logo.png\");", "}"),
    "Program.cs": _k("var builder = WebApplication.CreateBuilder(args);", "var app = builder.Build();", "if (app.Environment.IsDevelopment())", "{", "    app.UseDeveloperExceptionPage();", "}", "app.Run();"),
    "Startup/SwaggerBoundary.cs": _k("public static class SwaggerBoundary", "{", "    public static void Use(WebApplication app, IWebHostEnvironment env)", "    {", "        if (env.IsDevelopment())", "        {", "            // docs only", "            // in development", "            app.UseSwagger();", "        }", "    }", "}"),
    "Controllers/BoundaryController.cs": _ctrl(["    [AllowAnonymous]", "    [HttpGet]", "    [Route(\"a\")]", "    public IActionResult Login() { return View(); }"]),
    "Startup/SwaggerSafe.cs": _k("public static class SwaggerSafe", "{", "    public static void Use(WebApplication app, IWebHostEnvironment env)", "    {", "        if (env.IsDevelopment())", "        {", "            app.UseSwagger();", "            app.UseSwaggerUI();", "        }", "    }", "}"),
    "Controllers/SafeProfileController.cs": _ctrl(["    public async Task<IActionResult> Edit(int id)", "    {", "        var user = await _db.Users.FindAsync(id);", "        await TryUpdateModelAsync(user, \"\", u => u.Name, u => u.Email);", "        return View(user);", "    }"]),
    "Pages/Safe.aspx": _k("<%@ Page Language=\"C#\" ValidateRequest=\"true\" EnableViewStateMac=\"true\" %>", "<html><body><%: Request.QueryString[\"q\"] %></body></html>"),
    "appsettings.json": _k("{", "  \"Jwt\": { \"ValidateLifetime\": true, \"RequireHttpsMetadata\": true },", "  \"Logging\": { \"LogLevel\": { \"Default\": \"Information\" } }", "}"),
}

YAPI_C = "CANARY_YAPI_"
_AUTH, _AUTHE = "<configuration><system.webServer><security><authentication>", "</authentication></security></system.webServer></configuration>"
KIRLI_YAPI = {  # id -> (yol, icerik: str | bytes)
    "custom-errors-off": ("a/web.config", _k("<configuration><system.web>", f"  <customErrors mode=\"Off\" /> <!-- {YAPI_C}CUSTERR -->", "</system.web></configuration>")),
    "compilation-debug": ("b/web.config", _k("<configuration><system.web>", f"  <compilation debug=\"true\" targetFramework=\"4.8\" /> <!-- {YAPI_C}DEBUG -->", "</system.web></configuration>")),
    "trace-enabled": ("c/web.config", _k("<configuration><system.web>", f"  <trace enabled=\"true\" localOnly=\"false\" /> <!-- {YAPI_C}TRACE -->", "</system.web></configuration>")),
    "http-errors-detailed": ("d/web.config", _k("<configuration><system.webServer>", f"  <httpErrors errorMode=\"Detailed\" /> <!-- {YAPI_C}HTTPERR -->", "</system.webServer></configuration>")),
    "machinekey-in-repo": ("e/web.config", _k("<configuration><system.web>", "  <machineKey validationKey=\"CANARY_YAPI_MACHINEKEY_VALIDATION_0123456789ABCDEF\" validation=\"HMACSHA256\" />", "</system.web></configuration>")),
    "version-header": ("f/web.config", _k("<configuration><system.web>", f"  <httpRuntime targetFramework=\"4.8\" enableVersionHeader=\"true\" /> <!-- {YAPI_C}VERSION -->", "</system.web></configuration>")),
    "extended-protection-off": ("k/web.config", _k(_AUTH, "    <windowsAuthentication enabled=\"true\">", f"      <extendedProtection tokenChecking=\"None\" /> <!-- {YAPI_C}EPNONE -->", "    </windowsAuthentication>", _AUTHE)),
    "appsettings-secret": ("g/appsettings.json", _k("{", "  \"ConnectionStrings\": {", "    \"Default\": \"Server=db.example.test;Database=app;User Id=app;Password=CANARY_YAPI_DBPASS_0123;\"", "  }", "}")),
    "ship-development-settings": ("h/appsettings.Development.json", _k("{", "  \"Logging\": { \"LogLevel\": { \"Default\": \"Debug\" } }", "}")),
    "ship-pdb": ("i/bin/App.pdb", b"BSJB\x00fake-pdb\x00" + YAPI_C.encode() + b"PDB\n"),
    "dataprotection-key": ("j/DataProtection-Keys/key-0a1b2c3d.xml", _k("<?xml version=\"1.0\" encoding=\"utf-8\"?>", f"<key id=\"0a1b2c3d\"><descriptor>{YAPI_C}KEYXML</descriptor></key>")),
}

TEMIZ_YAPI = {
    "web.config": _k("<configuration>", "  <system.web>", "    <customErrors mode=\"RemoteOnly\" />", "    <compilation debug=\"false\" targetFramework=\"4.8\" />", "    <trace enabled=\"false\" />", "    <httpRuntime targetFramework=\"4.8\" enableVersionHeader=\"false\" />", "    <machineKey validationKey=\"AutoGenerate,IsolateApps\" decryptionKey=\"AutoGenerate,IsolateApps\" />", "  </system.web>", "  <system.webServer>", "    <httpErrors errorMode=\"DetailedLocalOnly\" />", "  </system.webServer>", "</configuration>"),
    "appsettings.json": _k("{", "  \"ConnectionStrings\": {", "    \"Default\": \"Server=db.example.test;Database=app;Integrated Security=true\",", "    \"Legacy\": \"Server=db.example.test;Database=old;Password=<set via user-secrets>;\"", "  },", "  \"Smtp\": { \"Password\": \"\" },", "  \"Auth\": { \"ClientSecret\": \"<set via user-secrets>\", \"Token\": \"${API_TOKEN}\", \"Pwd\": \"changeme\", \"TokenEndpoint\": \"https://example.test/token\" }", "}"),
    "appsettings.Production.json": _k("{", "  \"Logging\": { \"LogLevel\": { \"Default\": \"Warning\" } }", "}"),
    "Bin/readme-pdb.txt": "notes about symbol files; no symbol file is shipped\n",
    "docs/monkey-config.xml": _k("<?xml version=\"1.0\" encoding=\"utf-8\"?>", "<settings />"),
}

def _cls(ad, *g):
    """Duz (denetleyici olmayan) sinif; her govde satirina kanarya yorumu eklenir (icerik sizarsa cikti kanarya tasir)."""
    return _k(f"public class {ad}", "{", *[f"    {x} // {C}{ad.upper()}" for x in g], "}")

def _m(ad, *g):
    """Ayni, ama `Controller` kalitimi + [Authorize] (yalniz kendi kimligini tetiklemek icin)."""
    return _k("[Authorize]", f"public class {ad} : Controller", "{", *[f"    {x} // {C}{ad.upper()}" for x in g], "}")


_Q = '"'
# id -> [(yol, icerik, tetik_sayisi)]: ALTERNATIF KOLLAR (R5-09): her kol AYRI dosyada, yalniz kendi kimligini tetikler; ilk kol KIRLI_SINK'te (n = 1 + toplam)
EKSTRA_SINK = {
    "sqli-efcore": [("Arms/Ef1.cs", _cls("Ef1", 'public object A(AppDb db, int id) => db.Users.FromSqlRaw($"SELECT * FROM Users WHERE Id = {id}");'), 1),
                    ("Arms/Ef2.cs", _cls("Ef2", 'public object A(AppDb db, int id) => db.Users.FromSqlRaw(string.Format("SELECT {0}", id));'), 1),
                    ("Arms/Ef3.cs", _cls("Ef3", 'public int A(AppDb db, string id) => db.Database.ExecuteSqlRaw("DELETE FROM T WHERE Id = " + id);'), 1),
                    ("Arms/Ef4.cs", _cls("Ef4", 'public Task<int> A(AppDb db, int id) => db.Database.ExecuteSqlRawAsync($"DELETE FROM T WHERE Id = {id}");'), 1),
                    ("Arms/Ef5.cs", _cls("Ef5", 'public object A(AppDb db, string sql) => db.Users.FromSqlRaw(sql + " WHERE 1 = 1");'), 1),
                    ("Arms/Ef6.cs", _cls("Ef6", 'public object A(AppDb db, int id) => db.Users.FromSqlRaw(String.Format("SELECT {0}", id));'), 1),
                    ("Arms/Ef7.cs", _cls("Ef7", 'public object A(AppDb db, string x) => db.Users.FromSqlRaw(String.Concat("SELECT ", x));'), 1),
                    ("Arms/Ef8.cs", _cls("Ef8", 'public object A(AppDb db, string[] p) => db.Users.FromSqlRaw(string.Join(",", p));'), 1)],
    "sqli-sqlcommand": [("Arms/Sc1.cs", _cls("Sc1", 'var c = new NpgsqlCommand("SELECT " + x, conn);'), 1), ("Arms/Sc2.cs", _cls("Sc2", 'var c = new MySqlCommand($"SELECT {x}", conn);'), 1),
                        ("Arms/Sc3.cs", _cls("Sc3", 'cmd.CommandText = "SELECT * FROM T WHERE Id = " + id;'), 1), ("Arms/Sc4.cs", _cls("Sc4", 'cmd.CommandText = $"SELECT {id}";'), 1),
                        ("Arms/Sc5.cs", _cls("Sc5", 'var a = new SqlDataAdapter("SELECT " + q, conn);'), 1), ("Arms/Sc6.cs", _cls("Sc6", 'var c = new OleDbCommand("SELECT " + a, conn);'), 1),
                        ("Arms/Sc7.cs", _cls("Sc7", 'var c = new OdbcCommand($"SELECT {a}", conn);'), 1), ("Arms/Sc8.cs", _cls("Sc8", 'var c = new SqlCommand(String.Format("SELECT {0}", x), conn);'), 1)],
    "xss-html-raw": [("Arms/Xs1.aspx", _k('<%= Request["q"] %> <%-- ' + C + 'XS1 --%>'), 1), ("Arms/Xs2.cs", _cls("Xs2", 'public void A(HttpResponse Response) { Response.Write("hi " + Request["n"]); }'), 1),
                     ("Arms/Xs3.razor", _k(f"<div>@Html.Raw(Model.Body)</div> @* {C}XS3 *@"), 1), ("Arms/Xs4.master", _k('<%= Request.QueryString["q"] %> <%-- ' + C + 'XS4 --%>'), 1),
                     ("Arms/Xs5.svc", _k('<%= Request["q"] %> <%-- ' + C + 'XS5 --%>'), 1), ("Arms/Xs6.ASPX", _k('<%= Request["q"] %> <%-- ' + C + 'XS6 --%>'), 1)],
    "open-redirect": [("Arms/Rd1.cs", _cls("Rd1", 'public void A() { Response.Redirect(Request.QueryString["url"]); }'), 1), ("Arms/Rd2.cs", _cls("Rd2", "public void A() { Response.Redirect(url, false); }"), 1),
                      ("Arms/Rd3.cs", _cls("Rd3", "public void A() { Response.Redirect(url, true); }"), 1), ("Arms/Rd4.cs", _cls("Rd4", "public object A() { return Redirect(baseUrl + returnUrl); }"), 1),
                      ("Arms/Rd5.cs", _cls("Rd5", "public object A() { return RedirectPermanent(target); }"), 1),
                      ("Arms/Rd6.cs", _cls("Rd6", "public void A() { Response.Redirect(url); }", "public void B() { Response.Redirect(url); }"), 1),  # dosya basina TEK konum (-m1)
                      ("Arms/Rd7.aspx", _k("<% Response.Redirect(url); %> <%-- " + C + "RD7 --%>"), 1)],
    "authz-no-authorize": [("Arms/Az1.cs", _k(f"public class Az1 : ControllerBase // {C}AZ1", "{", "}"), 1), ("Arms/Az2.cs", _k(f"public class Az2 : ApiController // {C}AZ2", "{", "}"), 1),
                           ("Arms/Az3.cs", _k(f"public class Az3 : Microsoft.AspNetCore.Mvc.Controller // {C}AZ3", "{", "}"), 1)],
    "csrf-antiforgery": [("Arms/Cs1.cs", _cls("Cs1", "[HttpPut]", "public void A() { }"), 1), ("Arms/Cs2.cs", _cls("Cs2", "[HttpDelete]", "public void A() { }"), 1),
                         ("Arms/Cs3.cs", _cls("Cs3", "[HttpPatch]", "public void A() { }"), 1),
                         ("Arms/Cs4.cs", _cls("Cs4", "[HttpPost]", "[ValidateAntiForgeryToken]", "[IgnoreAntiforgeryToken]", "public void A() { }"), 1)],
    "cors-any-credentials": [("Arms/Co1.cs", _cls("Co1", "public void A(CorsPolicyBuilder b) { b.SetIsOriginAllowed(origin => true)", "  .AllowCredentials(); }"), 1)],
    "jwt-validation-off": [(f"Arms/Jw{i}.cs", _cls(f"Jw{i}", f"public bool X = new TokenValidationParameters {{ {kw} = false }} != null;"), 1)
                           for i, kw in enumerate(("ValidateIssuerSigningKey", "ValidateIssuer", "ValidateAudience", "RequireSignedTokens", "RequireHttpsMetadata"), 1)]
    + [("Arms/Jw6.json", _k("{", '  "Jwt": { "ValidateIssuerSigningKey": false }', "}"), 1), ("Arms/Jw7.json", _k("{", '  "Jwt": { "ValidateLifetime": "false" }', "}"), 1)],
    "deser-binaryformatter": [(f"Arms/Ds{i}.{'CS' if i == 1 else 'cs'}", _cls(f"Ds{i}", f"private readonly object f = new {t}();"), 1)
                              for i, t in enumerate(("LosFormatter", "ObjectStateFormatter", "NetDataContractSerializer", "SoapFormatter"), 1)],
    "deser-typenamehandling": [(f"Arms/Tn{i}.cs", _cls(f"Tn{i}", f"public JsonSerializerSettings S = new JsonSerializerSettings {{ TypeNameHandling = TypeNameHandling.{t} }};"), 1)
                               for i, t in enumerate(("All", "Objects", "Arrays"), 1)]
    + [("Arms/Tn4.json", _k("{", '  "TypeNameHandling": "All"', "}"), 1), ("Arms/Tn5.json", _k("{", '  "TypeNameHandling": 3', "}"), 1)],
    "xml-dtd": [("Arms/Dt1.cs", _cls("Dt1", "public XmlReaderSettings S = new XmlReaderSettings { ProhibitDtd = false };"), 1),
                ("Arms/Dt2.cs", _cls("Dt2", "public XmlReaderSettings S = new XmlReaderSettings { XmlResolver = new XmlUrlResolver() };"), 1)],
    "process-start": [("Arms/Ps1.cs", _cls("Ps1", "public void A(string cmd) { Process.Start(cmd); }"), 1), ("Arms/Ps2.cs", _cls("Ps2", 'public void A(string arg) { Process.Start($"tool {arg}"); }'), 1),
                      ("Arms/Ps3.cs", _cls("Ps3", 'public void A(string a, string b) { Process.Start("cmd.exe", a + b); }'), 1),
                      ("Arms/Ps4.cs", _cls("Ps4", 'public void A(string[] p) { Process.Start("cmd.exe", string.Join(" ", p)); }'), 1)],
    "path-combine": [("Arms/Pc1.cs", _cls("Pc1", 'public string A(string name) => Path.Combine("uploads", $"{name}.png");'), 1),
                     ("Arms/Pc2.cs", _cls("Pc2", "public string A(IWebHostEnvironment _env, string userPath) => Path.Combine(_env.WebRootPath, userPath);"), 1),
                     ("Arms/Pc3.cs", _cls("Pc3", "public string A(string root, IFormFile file) => Path.Combine(root, file.FileName);"), 1)],
    "devexception-page": [("Arms/Dv1.cs", _cls("Dv1", "public void A(WebApplication app, IWebHostEnvironment env) { if (env.IsStaging()) { app.UseDeveloperExceptionPage(); } }"), 1)],
    "swagger-prod": [("Arms/Sw1.cs", _cls("Sw1", "public void A(WebApplication app) { app.UseSwaggerUI(); }"), 1), ("Arms/Sw2.cs", _cls("Sw2", "public void A(WebApplication app) { app.MapSwagger(); }"), 1)],
    "mass-assignment": [("Arms/Ma1.cs", _m("Ma1", "public void A(User u) { UpdateModel(u); }"), 1), ("Arms/Ma2.cs", _m("Ma2", "public void A(User u) { TryUpdateModel(u); }"), 1),
                        ("Arms/Ma3.cs", _m("Ma3", "public async Task A(User u) { await UpdateModelAsync(u); }"), 1)],
    "classic-validaterequest": [("Arms/Vr1.cs", _cls("Vr1", "[ValidateInput(false)]", "public void A() { }"), 1), ("Arms/Vr2.cs", _cls("Vr2", "[AllowHtml]", "public string Body { get; set; }"), 1),
                                ("Arms/Vr3.ASPX", _k('<%@ Page ValidateRequest="false" %> <%-- ' + C + 'VR3 --%>'), 1)],
    "classic-viewstatemac": [("Arms/Vm1.Config", _k("<configuration><system.web>", f'  <pages enableViewStateMac="false" /> <!-- {C}VM1 -->', "</system.web></configuration>"), 1),
                             ("Arms/Vm2.cs", _cls("Vm2", "public void A() { EnableViewStateMac = false; }"), 1), ("Arms/Vm3.master", _k('<%@ Master EnableViewStateMac="false" %> <%-- ' + C + 'VM3 --%>'), 1)],
}

_WC = "<configuration><system.web>"
_WE = "</system.web></configuration>"
_SEC = ("ApiKey", "ClientSecret", "Token", "SecretKey", "SigningKey", "JwtKey", "Pwd", "Passwd", "AccessKey", "PrivateKey", "Api_Key", "EncryptionKey", "SharedKey", "Password", "AccountKey", "SharedAccessKey", "PrimaryKey", "SecondaryKey", "Passphrase", "Api-Key")
EKSTRA_YAPI = {
    "custom-errors-off": [("x1/Web.Config", _k(_WC, "  <customErrors mode='Off' />", _WE), 1), ("x2/web.config", _k(_WC, '  <customErrors mode="off">', "  </customErrors>", _WE), 1),
                          ("x10/web.config", _k(_WC, '  <!-- legacy --> <customErrors mode="Off" />', _WE), 1)],
    "compilation-debug": [("x3/web.config", _k(_WC, "  <compilation debug='True' targetFramework='4.8' />", _WE), 1)],
    "trace-enabled": [("x4/web.config", _k(_WC, "  <trace enabled='true' />", _WE), 1)],
    "http-errors-detailed": [("x5/web.config", _k("<configuration><system.webServer>", "  <httpErrors errorMode='Detailed' />", "</system.webServer></configuration>"), 1)],
    "machinekey-in-repo": [("x6/web.config", _k(_WC, '  <machineKey decryptionKey="0123456789ABCDEF0123456789ABCDEF" />', _WE), 1),
                           ("x7/web.config", _k(_WC, "  <machineKey validationKey='CANARY_YAPI_MKQUOTE_0123456789' />", _WE), 1)],
    "version-header": [("x9/web.config", _k(_WC, "  <httpRuntime enableVersionHeader='true' />", _WE), 1)],
    "extended-protection-off": [("k2/applicationHost.config", _k(_AUTH, '  <windowsAuthentication enabled="true" />', _AUTHE), 1), ("k3/web.config", _k(_AUTH, "  <windowsAuthentication useKernelMode='true' enabled='True' />", _AUTHE), 1),
                                ("k4/web.config", _k(_AUTH, "  <extendedProtection flags='None' tokenChecking='None'>", "  </extendedProtection>", _AUTHE), 1)],
    "appsettings-secret": [("g2/appsettings.json", _k("{", *[f'  "{n}": "CANARY_YAPI_S{i:02d}_realvalue",' for i, n in enumerate(_SEC, 1)], '  "End": 1', "}"), len(_SEC)),
                           ("g3/appsettings.Production.json", '{"Db":{"Password":"CANARY_YAPI_MINIFIED_Real123"},"Note":"yourapp.example.test"}\n', 1),
                           ("g4/appsettings.json", _k("{", '  "Default": "Server=db.example.test;Pwd=CANARY_YAPI_PWDALT_Real;"', "}"), 1),
                           # V2-09/V5-08: yer tutucu sozcugu ANAHTARDA ya da DEGERIN yalniz basinda → gercek sir, FOUND kalir (TAM deger eslesmesi)
                           ("g5/appsettings.json", _k("{", *[f'  "{n}": "CANARY_YAPI_K{i}_0123456789abcdef",' for i, n in enumerate(("TodoApiKey", "YourServiceToken", "ChangeFeedSecret", "ReplaceWorkerPassword", "__Secret", "xxxToken"), 1)], '  "End": 1', "}"), 6),
                           ("g6/appsettings.json", _k("{", '  "ApiKey": "Changelog_Admin#99_CANARY_YAPI_V1",', '  "SigningKey": "Todo2024-Real-Signing-Key_CANARY_YAPI_V2",', '  "Password": "Yourcompany#2024Real_CANARY_YAPI_V3",',
                                                     '  "Token": "https://u:CANARY_YAPI_V4@x.example.test/",', '  "Db": "Server=db;Pwd=Yourcompany#2024Real_CANARY_YAPI_V5;"', "}"), 5),
                           # V2-07: baglanti dizesi AccountKey=/SharedAccessKey= ve mongodb(+srv)://kullanici:parola@
                           ("g7/appsettings.json", _k("{", '  "Storage": "DefaultEndpointsProtocol=https;AccountName=a;AccountKey=CANARY_YAPI_ACC_abcdef==;",', '  "Bus": "Endpoint=sb://x.example.test/;SharedAccessKey=CANARY_YAPI_SAS_abcdef",',
                                                     '  "Mongo1": "mongodb+srv://appuser:CANARY_YAPI_MONGO1@cluster0.example.test/db",', '  "Mongo2": "mongodb://appuser:CANARY_YAPI_MONGO2@db.example.test/db"', "}"), 4),
                           # ayni satirda gercek sir + SONDA yer tutucu: dislama yalniz o DEGERE uygulanir (satirin tamamina degil: `grep -o`)
                           ("g8/appsettings.json", _k("{", '  "Default": "Server=db.example.test;Pwd=CANARY_YAPI_MIXED;AccountKey=<set via secrets>"', "}"), 1)],
    "ship-development-settings": [("h2/appsettings.development.json", _k("{ }"), 1), ("h3/bin/appsettings.Development.json", _k("{ }"), 1)],
    "ship-pdb": [("i2/App.PDB", b"BSJB\x00upper\n", 1), ("i3/bin/Debug/Lib.pdb", b"BSJB\x00nested\n", 1)],
    "dataprotection-key": [("j2/keys/key-abc.xml", _k("<key />"), 1), ("j3/DataProtection-Keys/anything.xml", _k("<key />"), 1)],
}

# yakin-iska + dislama tuzaklari (hepsi NONE): bin/ obj/ node_modules/ .git/ (buyuk-kucuk harf dahil) altindaki kirli dosya taranmaz; yorumlanmis ayar, kisa/otomatik anahtar, kimlik-olmayan ad
TEMIZ_SINK_EK = {
    "Startup/CorsAnyNoCreds.cs": _k("public static class CorsAnyNoCreds", "{", "    public static void Add(CorsPolicyBuilder b) { b.AllowAnyOrigin().AllowAnyMethod(); }", "}"),
    "Startup/CorsAnyCreds.cs": _k("public static class CorsAnyCreds", "{", "    // AllowAnyOrigin with AllowCredentials throws at startup in ASP.NET Core: not open", "    public static void Add(CorsPolicyBuilder b) { b.AllowAnyOrigin().AllowCredentials(); }", "}"),
    "Startup/CorsReflectNoCreds.cs": _k("public static class CorsReflectNoCreds", "{", "    public static void Add(CorsPolicyBuilder b) { b.SetIsOriginAllowed(_ => true).AllowAnyMethod(); }", "}"),
    "Startup/CorsAllowList.cs": _k("public static class CorsAllowList", "{", "    public static void Add(CorsPolicyBuilder b) { b.SetIsOriginAllowed(o => o.EndsWith(\".example.test\")).AllowCredentials(); }", "}"),
    "Services/PathTrusted.cs": _k("public class PathTrusted", "{", "    public string A(IWebHostEnvironment e) => Path.Combine(e.ContentRootPath, \"logs\");", "    public string B() => Path.Combine(Path.GetTempPath(), \"x.tmp\");", "    public string C() => Path.Combine(AppContext.BaseDirectory, \"x\");", "    public string D() => Path.Combine(\"App_Data\", $\"report.png\");", "    public string E() => Path.Combine(Server.MapPath(\"~/App_Data\"), \"x.txt\");", "    public string F() => Path.Combine(Directory.GetCurrentDirectory(), \"x\");", "    public string G() => Path.Combine(Environment.CurrentDirectory, \"x\");", "}"),
    "Services/RedirectLiteral.cs": _k("public class RedirectLiteral", "{", "    public void A() { Response.Redirect(\"~/Default.aspx\", false); }", "    public void B(string y) { Response.Redirect(\"/x\" + y); }", "}"),
    "Startup/DevByName.cs": _k("public static class DevByName", "{", "    public static void Use(WebApplication app, IWebHostEnvironment env)", "    {", "        if (env.EnvironmentName == \"Development\") { app.UseDeveloperExceptionPage(); }", "    }", "}"),
    "Controllers/AnonBenignController.cs": _k("[Authorize]", "public class AnonBenignController : Controller", "{", *sum([[f"    [AllowAnonymous]", f"    public IActionResult {n}() {{ return View(); }}", "    // spacer", "    // spacer", "    // spacer"] for n in ("Logout", "SignIn", "SignOut", "Register", "SignUp", "Forgot", "Reset", "Confirm", "AccessDenied", "Error", "Health")], []), "}"),
    # yalniz BUYUK harfli dizin adlari: Windows (buyuk/kucuk harf duyarsiz dosya sistemi) kucuk harfli kardesle birlesmesin → `-iname` ile budama gercekten sinanir
    "Bin/Trap.cs": _k("public class BinTrap { object f = new BinaryFormatter(); }"), "OBJ/Debug/Trap.cs": _k("public class ObjTrap { object f = new BinaryFormatter(); }"),
    "NODE_MODULES/pkg/Trap.cs": _k("public class NmTrap { object f = new BinaryFormatter(); }"), ".GIT/hooks/Trap.cs": _k("public class GitTrap { object f = new BinaryFormatter(); }"),
    "NODE_MODULES/pkg/appsettings.json": _k("{", '  "ValidateLifetime": false', "}"),
}
TEMIZ_SINK.update(TEMIZ_SINK_EK)

TEMIZ_YAPI_EK = {
    "commented/web.config": _k("<configuration>", "  <!-- <customErrors mode=\"Off\" /> -->", "  <system.web> <!-- <compilation debug=\"true\" /> --> <customErrors mode=\"On\" />", "  <!--", "    <trace enabled=\"true\" />", "    <machineKey validationKey=\"CANARY_YAPI_COMMENTED_0123456789ABCDEF\" />", "  -->", "    <httpRuntime enableVersionHeader=\"false\" />", "  </system.web>", "</configuration>"),
    # Require/Allow + flags="None" · kapali Windows kimlik dogrulamasi · alt ogeli etkin bolum (ayni satirda kapanmaz) · baska oge → NONE
    "ep/web.config": _k(_AUTH, '  <windowsAuthentication enabled="true">', '    <extendedProtection tokenChecking="Require" flags="None" />', "  </windowsAuthentication>", '  <windowsAuthentication enabled="false" useKernelMode="true" />', '  <basicAuthentication enabled="true" />', _AUTHE),
    "ep2/web.config": _k(_AUTH, '  <windowsAuthentication enabled="true"><extendedProtection tokenChecking="Allow" /></windowsAuthentication>', _AUTHE),
    "shortkey/web.config": _k(_WC, "  <machineKey validationKey=\"abc123\" decryptionKey=\"AutoGenerate\" />", _WE),
    "near/appsettings.json": _k("{", "  \"PasswordPolicy\": { \"RequireDigit\": true, \"MinLength\": 8 },", "  \"TokenLifetimeMinutes\": 60,", "  \"Mixed\": { \"Pwd2\": \"ChangeMe\", \"ApiKey\": \"__REPLACE__\" },", "  \"Holders\": {", "    \"Pwd3\": \"your-password-here\",", "    \"Pwd4\": \"xxxxxxxx\",", "    \"Pwd5\": \"********\",", "    \"Pwd6\": \"TODO\",", "    \"Pwd7\": \"%DB_PASS%\",", "    \"Pwd8\": \"{{pass}}\",", "    \"Pwd9\": \"replace-me\"", "  }", "}"),
    "near/appsettings.Staging.json": '{"Db":{"Password":"<set via user-secrets>"},"Note":"yourapp.example.test"}\n',
    # V2-10: yer tutucu bicimleri (KeyVault, Azure DevOps $(X), Octopus #{X}#, [[x]], URL), parola yer tutuculu kimlik URL'si, bagl. dizesi yer tutuculari, sir sozcuklu ama sir OLMAYAN adlar (policy|type|lifetime|name|length|expir*|endpoint|header)
    "near/appsettings.Extra.json": _k("{", '  "A": { "Pwd10": "[[pass]]", "Pwd11": "$(DbPassword)", "Pwd12": "#{DbPassword}#", "Pwd13": "@Microsoft.KeyVault(SecretUri=https://kv.example.test/s/)" },', '  "SecretUrl": "https://example.test/s", "Mongo": "mongodb://appuser:${MONGO_PW}@db.example.test/db", "Conn": "Server=x;Pwd=${DB_PW};AccountKey=<set via secrets>;SharedAccessKey=${SAS_KEY};",', '  "PasswordPolicy": "Strong1", "TokenType": "Bearer", "TokenLifetime": "01:00:00", "SecretName": "kv-db-secret", "MinPasswordLength": "12", "TokenExpiry": "2h", "TokenEndpoint": "/connect/token", "ApiKeyHeader": "X-Api-Key"', "}"),
    "mk/web.config": _k(_WC, *[f'  <machineKey validationKey="{v}" />' for v in ("#{MachineKeyValidationKey}#", "${MACHINE_KEY_VALIDATION}", "%MACHINE_KEY_VALIDATION%", "{{machine_key_validation}}", "<set via user secrets>", "[[machine_key_validation]]", "@Microsoft.KeyVault(SecretUri=https://kv.example.test/mk/)")], _WE),
    "NODE_MODULES/x/appsettings.json": _k("{", '  "Password": "CANARY_YAPI_NODEMOD_realvalue"', "}"),
    "OBJ/Debug/web.config": _k(_WC, "  <compilation debug=\"true\" />", _WE), ".GIT/hooks/web.config": _k(_WC, "  <customErrors mode=\"Off\" />", _WE),
    "Bin/appsettings.json": _k("{", '  "Password": "CANARY_YAPI_BINJSON_realvalue"', "}"),
    "OBJ/App.pdb": b"BSJB\x00obj\n", "NODE_MODULES/x/App.pdb": b"BSJB\x00nm\n", ".GIT/x/key-aa.xml": _k("<key />"), "NODE_MODULES/x/appsettings.Development.json": _k("{ }"),
    "OBJ/Up.PDB": b"BSJB\x00objup\n",
}
TEMIZ_YAPI.update(TEMIZ_YAPI_EK)

def _yaz(kok, yol, icerik):
    p = Path(kok) / yol
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(icerik if isinstance(icerik, bytes) else icerik.encode("utf-8"))

def _agac(kok, ad, dosyalar):
    """`kok/<ad>` altina {yol: icerik} agacini yazar; ROOT yolunu doner."""
    p = Path(kok) / ad
    p.mkdir(parents=True, exist_ok=True)
    for yol, icerik in dosyalar.items():
        _yaz(p, yol, icerik)
    return p

def kur(kok, ad, kirli):
    """`kok/<ad>-kirli|temiz` altina agaci yazar; ROOT yolunu doner. ad: 'sink' | 'yapi'."""
    k = {"sink": (KIRLI_SINK, TEMIZ_SINK), "yapi": (KIRLI_YAPI, TEMIZ_YAPI)}[ad]
    return _agac(kok, f"{ad}-{'kirli' if kirli else 'temiz'}", dict(k[0].values()) if kirli else k[1])

def bos(kok):
    """Girdisiz agac: ROOT var ama icinde hicbir dosya yok."""
    return _agac(kok, "bos", {})

def yok(kok):
    """Olmayan ROOT yolu."""
    return Path(kok) / "yok-boyle-bir-dizin"

def yalniz_json(kok):
    """Yalniz `appsettings.json` tasiyan agac: .cs/.aspx/.config YOK ve baska .NET dosyasi da yok → o turlere bagli denetimler NOT_APPLICABLE (asla NONE) olmali."""
    return _agac(kok, "yalniz-json", {"appsettings.json": _k("{", "  \"Logging\": { \"LogLevel\": { \"Default\": \"Warning\" } }", "}")})


JSON_BEKLENEN = {"sink": {k: ("NONE" if k in ("jwt-validation-off", "deser-typenamehandling") else "NOT_APPLICABLE") for k in SINK_KIMLIK},
                 "yapi": {k: ("NOT_APPLICABLE" if k in YAPI_KIMLIK[:7] else "NONE") for k in YAPI_KIMLIK}}
SINIR = (0, 99, 100, 199, 200, 249)  # 100'luk dilim sinirlari: ilk/son/ilk-sonraki elemanlar (250 dosyalik agacta)

def kollar(kok, ad):
    """[(ROOT, {kimlik: ("FOUND", n)})]: KIRLI (ilk kol) + EKSTRA kollar, her biri ayri dosyada (n = tetik konumu sayisi)."""
    kir, ek = (KIRLI_SINK, EKSTRA_SINK) if ad == "sink" else (KIRLI_YAPI, EKSTRA_YAPI)
    p = _agac(kok, f"kollar-{ad}", {**dict(kir.values()), **{y: ic for ks in ek.values() for y, ic, _ in ks}})
    return [(p, {i: ("FOUND", 1 + sum(n for _, _, n in ek.get(i, []))) for i in KIMLIK[ad]})]

def _kirli_dosya(i):
    return _k(f"public class D{i}", "{", f'    public object A(AppDb db, string n) => db.Users.FromSqlRaw("SELECT " + n); // {C}BIG', "    public object B() { return Redirect(returnUrl); }",
              '    public void C(IServiceCollection s) => s.AddCors(o => o.AddPolicy("p", b => b.SetIsOriginAllowed(_ => true).AllowCredentials()));', "    public void D(WebApplication app) { app.UseDeveloperExceptionPage(); }",
              "    [AllowAnonymous]", "    // x1", "    // x2", "    // x3", "    public object E() { return null; }", "    public string F(string root, string name) => Path.Combine(root, name);", "}")

def buyuk(kok, ad):
    """[(ROOT, {kimlik: (hukum, n | None)})]: 250 dosyalik agac(lar); kirli dosya 100'luk dilim sinirlarinda (SINIR) → 7 mod (g f k w x s + on-gecis) hicbir dosyayi atlamamali."""
    if ad == "sink":
        p = Path(kok) / "buyuk-sink"
        for i in range(250):
            _yaz(p, f"src/f{i:03d}.cs", _kirli_dosya(i) if i in SINIR else f"public class C{i} {{ }}\n")
        _yaz(p, "zz/appsettings.json", "{ }\n")  # siralamada SON: FA indeksi = .cs indeksi
        bek = {i: ("NONE", None) for i in SINK_KIMLIK}
        bek.update({i: ("FOUND", len(SINIR)) for i in ("sqli-efcore", "open-redirect", "cors-any-credentials", "devexception-page", "authz-allowanonymous", "path-combine")})
        return [(p, bek)]
    c, j = Path(kok) / "buyuk-yapi-config", Path(kok) / "buyuk-yapi-json"
    for i in range(250):
        _yaz(c, f"cfg/f{i:03d}.config", _k('<compilation debug="true" /> <customErrors mode="Off" /> <!-- CANARY_YAPI_BIG -->', '<machineKey validationKey="CANARY_YAPI_BIG_0123456789ABCDEF" />') if i in SINIR else "<configuration />\n")
        _yaz(j, f"js/appsettings.f{i:03d}.json", '{ "ApiKey": "CANARY_YAPI_BIGJ_realvalue" }\n' if i in SINIR else "{ }\n")
    bc = {i: ("NONE", None) for i in YAPI_KIMLIK}
    bc.update({i: ("FOUND", len(SINIR)) for i in ("custom-errors-off", "compilation-debug", "machinekey-in-repo")})
    bc["appsettings-secret"] = ("NOT_MEASURED", None)  # yalniz .config var: web.config sirlari BURADA okunmaz
    bj = {i: ("NOT_APPLICABLE", None) for i in YAPI_KIMLIK[:7]}
    bj.update({"appsettings-secret": ("FOUND", len(SINIR)), "ship-development-settings": ("NONE", None), "ship-pdb": ("NONE", None), "dataprotection-key": ("NONE", None)})
    return [(c, bc), (j, bj)]

def _u16(s):
    return b"\xff\xfe" + s.encode("utf-16-le")

def utf16(kok, ad):
    """[(ROOT, {kimlik: (hukum, n, at, sebep)})]: UTF-16 (BOM'lu) dosya ASLA sessizce NONE olmaz: hukum NOT_MEASURED + GERCEK dosya sayisi (3 · V2-16a: sabit `1` degil), okunabilir kirli dosyanin FOUND'u korunur."""
    if ad == "sink":
        t = {"Clean.cs": "public class Clean { }\n", "Dirty.cs": 'public class Dirty { object A(AppDb db, string n) => db.Users.FromSqlRaw("SELECT " + n); }\n',
             **{f"Evil16{x}.cs": _u16("public class Evil { object f = new BinaryFormatter(); }\n") for x in "abc"}}
        return [(_agac(kok, "utf16-sink", t), {i: ("FOUND",) if i == "sqli-efcore" else ("NOT_MEASURED", None, None, 3) for i in SINK_KIMLIK})]
    cfg = '<configuration><customErrors mode="Off" /></configuration>\n'
    t = {"web.config": _u16(cfg), "u2/web.config": _u16(cfg), "u3/web.config": _u16(cfg), "appsettings.json": "{ }\n", "bad/web.config": cfg,  # bad: okunabilir kirli dosya, FOUND korunur
         "sub/appsettings.json": _u16('{ "ApiKey": "CANARY_YAPI_U16_realvalue" }\n')}
    bek = {i: ("NOT_MEASURED", None, None, 3) if i in YAPI_KIMLIK[1:7] else ("NONE",) for i in YAPI_KIMLIK}
    return [(_agac(kok, "utf16-yapi", t), {**bek, "custom-errors-off": ("FOUND",), "appsettings-secret": ("NOT_MEASURED", None, None, 1)})]

def sozlesme(kok, ad):
    """V2-16 sozlesmeleri (konum BIREBIR): dosya SON satirindaki tetik sonraki dosyaya atfedilmez (awk `fl(1)` / yorum sifirlama) · `[IgnoreAntiforgeryToken` dosya basina ILK satir (`-m1`) · bosluklu + Unicode yol dusmez (`chk` IFS)."""
    dolgu = lambda n, son: "".join(f"// f{i}\n" for i in range(n)) + son  # n dolgu satiri + son satir; sonunda satir sonu YOK
    if ad == "sink":
        t = {"A/a.cs": dolgu(6, "app.UseDeveloperExceptionPage();"), "A/b.cs": dolgu(5, "    [AllowAnonymous]"), "B/c.cs": dolgu(12, "// end\n"),
             "E/d.cs": _k("public class D", "{", "    [IgnoreAntiforgeryToken]", "    public void A() { }", "    [IgnoreAntiforgeryToken]", "    public void B() { }", "}"),
             "Kontrol/Rapor Ekranı.cs": _k("public class R", "{", "    void M(string cmd) { Process.Start(cmd); }", "}"), "Legacy/Plain.cs": _k("public class P", "{", "    void M(string cmd) { Process.Start(cmd); }", "}")}
        bek = {**{i: ("NONE",) for i in SINK_KIMLIK}, "devexception-page": ("FOUND", 1, "A/a.cs:7"), "authz-allowanonymous": ("FOUND", 1, "A/b.cs:6"), "csrf-antiforgery": ("FOUND", 1, "E/d.cs:3"),
               "process-start": ("FOUND", 2, "Kontrol/Rapor Ekranı.cs:3 Legacy/Plain.cs:3")}
    else:
        t = {"Yeni Klasör/web.config": _k(_WC, '  <compilation debug="true" />', _WE), "a/web.config": _k("<configuration>", "<!-- yorum hic kapanmaz"), "b/web.config": _k(_WC, '  <customErrors mode="Off" />', _WE)}
        bek = {**{i: ("NONE",) for i in YAPI_KIMLIK}, "compilation-debug": ("FOUND", 1, "Yeni Klasör/web.config:2"), "custom-errors-off": ("FOUND", 1, "b/web.config:2"), "appsettings-secret": ("NOT_MEASURED",)}
    return [(_agac(kok, f"sozlesme-{ad}", t), bek)]

def netyuzey(kok, ad):
    """V2-02: `.cs` YOK ama baska .NET dosyasi (.vb .vbhtml .dll .exe) VAR → hicbir kimlik NOT_APPLICABLE degil NOT_MEASURED + `no file of this type; 1 other .NET file(s)`."""
    sebep = r"^no file of this type; 1 other \.NET file"
    return [(_agac(kok, f"net-{e}", {f"x.{e}": b"MZ\x90\x00" if e in ("dll", "exe") else "Public Class X\nEnd Class\n"}), {i: ("NOT_MEASURED", None, None, sebep) for i in SINK_KIMLIK})
            for e in ("vb", "vbhtml", "dll", "exe")] if ad == "sink" else []

def okunamaz(kok, ad):
    """(ROOT, bek, kilitler) — V2-01: 1 okunamayan DOSYA + 1 okunamayan DIZIN (+ okunabilir bir FOUND dosyasi): her ilgili kimlik `<say> path(s)` ile NOT_MEASURED, FOUND korunur; kilitler izin reddi uygulanacak yollar."""
    if ad == "sink":
        t = {"ok/Open.cs": "public class Open { object A(string returnUrl) { return Redirect(returnUrl); } }\n", "lock/Locked.cs": "public class L { void M(string cmd) { Process.Start(cmd); } }\n", "lockdir/Hidden.cs": "public class H { }\n"}
        bek = {**{i: ("NOT_MEASURED", None, None, 2) for i in SINK_KIMLIK}, "open-redirect": ("FOUND", 1, "ok/Open.cs:1")}
    else:
        t = {"ok/web.config": '<configuration><customErrors mode="Off" /></configuration>\n', "lock/web.config": "<configuration/>\n", "lock/appsettings.json": "{ }\n", "lockdir/web.config": "<configuration/>\n", "lockdir/x.pdb": b"BSJB\x00"}
        bek = {**{i: ("NOT_MEASURED", None, None, 1 if i in DOSYA_VAR else 2) for i in YAPI_KIMLIK}, "custom-errors-off": ("FOUND", 1, "ok/web.config:1")}  # ada bakan 3 denetimde yalniz DIZIN sayilir
    p = _agac(kok, f"okunamaz-{ad}", t)
    return p, bek, [p / y for y in ("lock/Locked.cs", "lock/web.config", "lock/appsettings.json") if (p / y).exists()] + [p / "lockdir"]

def _engel(y, ac):
    """Izin reddini uygular (ac) ya da geri alir: POSIX chmod · Windows icacls `(RD)` (yalniz okuma/listeleme; `R` READ_CONTROL da reddeder → mkdtemp dizinlerinde (OWNER RIGHTS ACE) geri alma `Access denied` verir, dizin artik kalir). MSYS `test -r` ACL'yi GORMEZ, grep gorur."""
    k = getpass.getuser()
    if os.name == "nt":
        subprocess.run(["icacls", str(y), "/deny", f"{k}:(RD)"] if ac else ["icacls", str(y), "/remove:d", k], capture_output=True)
    else:
        os.chmod(y, 0 if ac else 0o700)

def _engelli(y):
    try:
        os.listdir(y) if Path(y).is_dir() else open(y, "rb").close()
    except OSError:
        return True
    return False

@contextlib.contextmanager
def kilitle(yollar):
    """Izin reddi uygular; yield True yalniz HEPSI etkiliyse (root, FAT...: False → vaka `ATLANDI(platform)`, sessiz PASS degil); cikista geri alinir."""
    k = []
    try:
        for y in yollar:
            k.append(y)
            _engel(y, True)
        yield all(_engelli(y) for y in k)
    finally:
        for y in reversed(k):
            _engel(y, False)

def beklenen_dosya(ad):
    """{kimlik: yol}: kirli agacta kimligin TEK tetik dosyasi."""
    return {i: y for i, (y, _) in (KIRLI_SINK if ad == "sink" else KIRLI_YAPI).items()}

def kanarya(ad):
    """Cikti ve betik cikisinda GECMEMESI gereken dizgeler (kirli + kol + yakin-iska agaclarindaki tum CANARY_* sozcukleri)."""
    onek = C if ad == "sink" else YAPI_C
    kay = [ic for _, ic in (KIRLI_SINK if ad == "sink" else KIRLI_YAPI).values()] + [ic for ks in (EKSTRA_SINK if ad == "sink" else EKSTRA_YAPI).values() for _, ic, _ in ks]
    kay += list((TEMIZ_SINK if ad == "sink" else TEMIZ_YAPI).values())
    return tuple(sorted({m for ic in kay for m in re.findall(onek + r"[A-Z0-9_]+", ic.decode("latin-1") if isinstance(ic, bytes) else ic)} | {onek + "BIG"}))

def anlik(kok):
    """Agacin (yol, boyut, mtime_ns) dokumu: salt-okuma kaniti (betik oncesi = sonrasi)."""
    return sorted((os.path.relpath(os.path.join(d, f), kok), os.stat(os.path.join(d, f)).st_size, os.stat(os.path.join(d, f)).st_mtime_ns)
                  for d, _, fs in os.walk(kok) for f in fs)
