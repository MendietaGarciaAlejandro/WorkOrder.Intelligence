using WorkOrder.Web.Components;

var constructor = WebApplication.CreateBuilder(args);
constructor.Services.AddRazorComponents().AddInteractiveServerComponents();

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
