using WorkOrder.Web.Components;

var constructor = WebApplication.CreateBuilder(args);
constructor.Services.AddRazorComponents().AddInteractiveServerComponents();
constructor.Services.AddHttpClient("api", cliente =>
{
    cliente.BaseAddress = new Uri(constructor.Configuration["Api:Direccion"] ?? "http://localhost:5282/");
    var clave = constructor.Configuration["Api:ClaveDemo"];
    if (!string.IsNullOrWhiteSpace(clave)) cliente.DefaultRequestHeaders.Add("X-Clave-Demo", clave);
});

var aplicacion = constructor.Build();
if (!aplicacion.Environment.IsDevelopment())
{
    aplicacion.UseExceptionHandler("/Error", createScopeForErrors: true);
    aplicacion.UseHsts();
}

aplicacion.UseStatusCodePagesWithReExecute("/not-found", createScopeForStatusCodePages: true);
aplicacion.UseAntiforgery();
aplicacion.MapStaticAssets();
aplicacion.MapRazorComponents<App>().AddInteractiveServerRenderMode();
aplicacion.Run();
