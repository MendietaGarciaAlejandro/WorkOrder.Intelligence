using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.RateLimiting;
using Microsoft.EntityFrameworkCore;
using WorkOrder.Api.Analisis;
using WorkOrder.Api.Datos;

var constructor = WebApplication.CreateBuilder(args);
var cadena = constructor.Configuration.GetConnectionString("WorkOrder");
constructor.Services.AddDbContext<BaseDatos>(opciones => opciones.UseNpgsql(cadena));
constructor.Services.AddScoped<ConsultasAnalisis>();
var analisisPorMinuto = Math.Clamp(constructor.Configuration.GetValue("Anthropic:AnalisisPorMinuto", 10), 1, 60);
constructor.Services.AddSingleton(PartitionedRateLimiter.Create<string, string>(tenant =>
    RateLimitPartition.GetFixedWindowLimiter(tenant, _ => new FixedWindowRateLimiterOptions
    {
        PermitLimit = analisisPorMinuto,
        Window = TimeSpan.FromMinutes(1),
        QueueLimit = 0
    })));
constructor.Services.AddHttpClient<IProveedorAnalisis, ProveedorAnthropic>(cliente =>
{
    var direccionPruebas = constructor.Configuration["Anthropic:DireccionPruebas"];
    var direccion = direccionPruebas is null ? new Uri("https://api.anthropic.com/") : new Uri(direccionPruebas);
    if (direccionPruebas is not null && (!constructor.Environment.IsDevelopment() || !direccion.IsLoopback))
        throw new InvalidOperationException("La dirección de pruebas solo está permitida en desarrollo y en el equipo local.");
    cliente.BaseAddress = direccion;
    cliente.Timeout = Timeout.InfiniteTimeSpan;
});
var aplicacion = constructor.Build();

if (aplicacion.Environment.IsDevelopment() && constructor.Configuration.GetValue<bool>("Demo:InicializarBaseDatos"))
{
    using var alcance = aplicacion.Services.CreateScope();
    await alcance.ServiceProvider.GetRequiredService<BaseDatos>().Database.EnsureCreatedAsync();
}

aplicacion.MapGet("/api/estado", () => Results.Ok(new { estado = "disponible" }));

var api = aplicacion.MapGroup("/api");
api.AddEndpointFilter(async (contexto, siguiente) =>
{
    var config = contexto.HttpContext.RequestServices.GetRequiredService<IConfiguration>();
    var proporcionada = contexto.HttpContext.Request.Headers["X-Clave-Demo"].ToString();
    var credenciales = config.GetSection("Demo:Usuarios").GetChildren();
    var usuario = credenciales.FirstOrDefault(x => ClavesIguales(x["Clave"], proporcionada));
    if (usuario is null || string.IsNullOrWhiteSpace(usuario["Tenant"]) || string.IsNullOrWhiteSpace(usuario["Planta"]) || string.IsNullOrWhiteSpace(usuario["Rol"]))
        return Results.Unauthorized();
    contexto.HttpContext.Items["usuario"] = new Usuario(usuario.Key, usuario["Tenant"]!, usuario["Planta"]!, usuario["Rol"]!);
    return await siguiente(contexto);
});

api.MapPost("/avisos", async (NuevoAviso entrada, HttpContext contexto, BaseDatos db, CancellationToken ct) =>
{
    var usuario = ObtenerUsuario(contexto);
    if (string.IsNullOrWhiteSpace(entrada.Descripcion) || entrada.Descripcion.Length > 4000 || entrada.CodigoActivo?.Length > 80)
        return Results.BadRequest(new { error = "La descripción es obligatoria y debe tener como máximo 4000 caracteres; el código admite hasta 80." });
    var aviso = new Aviso { Id = Guid.NewGuid(), Tenant = usuario.Tenant, Planta = usuario.Planta,
        Descripcion = entrada.Descripcion.Trim(), CodigoActivo = string.IsNullOrWhiteSpace(entrada.CodigoActivo) ? null : entrada.CodigoActivo.Trim(), CreadoEn = DateTime.UtcNow };
    db.Avisos.Add(aviso);
    await db.SaveChangesAsync(ct);
    return Results.Created($"/api/avisos/{aviso.Id}", new { aviso.Id });
});

api.MapGet("/avisos/{id:guid}", async (Guid id, HttpContext contexto, BaseDatos db, CancellationToken ct) =>
{
    var usuario = ObtenerUsuario(contexto);
    var aviso = await db.Avisos.AsNoTracking().SingleOrDefaultAsync(x => x.Id == id && x.Tenant == usuario.Tenant && x.Planta == usuario.Planta, ct);
    if (aviso is null) return Results.NotFound();
    var guardado = AnalisisGuardado.Leer(aviso.AnalisisJson);
    var orden = await db.Ordenes.AsNoTracking().SingleOrDefaultAsync(x => x.AvisoId == id && x.Tenant == usuario.Tenant && x.Planta == usuario.Planta, ct);
    var historial = orden is null ? [] : await db.Ordenes.AsNoTracking()
        .Where(x => x.Tenant == usuario.Tenant && x.Planta == usuario.Planta && x.ActivoId == orden.ActivoId && x.Id != orden.Id)
        .OrderByDescending(x => x.CreadoEn).Take(5).Select(x => new { x.Id, x.Resumen, x.Estado, x.CreadoEn }).ToListAsync(ct);
    return Results.Ok(new { aviso.Id, aviso.Descripcion, aviso.CodigoActivo, aviso.Estado, aviso.CreadoEn,
        Analisis = guardado?.Analisis, Orden = orden, Historial = historial,
        Trazabilidad = aviso.AnalisisJson is null ? null : new
        {
            aviso.Modelo, aviso.TokensEntrada, aviso.TokensSalida, aviso.LatenciaMs,
            VersionPrompt = guardado?.VersionPrompt, CosteEstimadoUsd = guardado?.CosteEstimadoUsd
        }, Consultas = guardado?.Consultas ?? [] });
});

api.MapPost("/avisos/{id:guid}/analizar", async (Guid id, HttpContext contexto, BaseDatos db, IProveedorAnalisis proveedor,
    PartitionedRateLimiter<string> limite, IConfiguration configuracion, CancellationToken ct) =>
{
    var usuario = ObtenerUsuario(contexto);
    var aviso = await db.Avisos.SingleOrDefaultAsync(x => x.Id == id && x.Tenant == usuario.Tenant && x.Planta == usuario.Planta, ct);
    if (aviso is null) return Results.NotFound();
    if (await db.Ordenes.AnyAsync(x => x.AvisoId == id, ct)) return Results.Conflict(new { error = "El aviso ya tiene una orden." });
    if (!configuracion.GetValue("Anthropic:Habilitado", true))
        return Results.Json(new { error = "El análisis remoto está desactivado." }, statusCode: 503);

    using var permiso = limite.AttemptAcquire(usuario.Tenant);
    if (!permiso.IsAcquired)
    {
        if (permiso.TryGetMetadata(MetadataName.RetryAfter, out var espera))
            contexto.Response.Headers.RetryAfter = Math.Ceiling(espera.TotalSeconds).ToString(System.Globalization.CultureInfo.InvariantCulture);
        return Results.Json(new { error = "Se ha alcanzado el límite de análisis del tenant." }, statusCode: 429);
    }

    ResultadoAnalisis resultado;
    try { resultado = await proveedor.AnalizarAsync(aviso.Descripcion, new(usuario.Tenant, usuario.Planta, aviso.CodigoActivo), ct); }
    catch (ErrorProveedor error) { return Results.Json(new { error = error.Message }, statusCode: error.Estado); }
    var analisis = resultado.Analisis;
    if (!analisis.EsValido()) return Results.UnprocessableEntity(new { error = "El análisis recibido no es válido." });
    var codigo = aviso.CodigoActivo ?? analisis.CodigoActivo;
    var activo = codigo is null ? null : await db.Activos.SingleOrDefaultAsync(x => x.Tenant == usuario.Tenant && x.Planta == usuario.Planta && x.Codigo == codigo, ct);
    aviso.AnalisisJson = JsonSerializer.Serialize(new AnalisisGuardado(analisis, resultado.VersionPrompt, resultado.CosteEstimadoUsd, resultado.Consultas));
    aviso.Modelo = resultado.Modelo;
    aviso.TokensEntrada = resultado.TokensEntrada;
    aviso.TokensSalida = resultado.TokensSalida;
    aviso.LatenciaMs = resultado.LatenciaMs;
    if (activo is null)
    {
        aviso.Estado = "Pendiente de identificar activo";
        await db.SaveChangesAsync(ct);
        return Results.UnprocessableEntity(new { error = "Identifica un activo válido de tu planta.", analisis, resultado.Consultas });
    }
    var historial = await db.Ordenes.AsNoTracking().Where(x => x.Tenant == usuario.Tenant && x.Planta == usuario.Planta && x.ActivoId == activo.Id)
        .OrderByDescending(x => x.CreadoEn).Take(5).Select(x => new { x.Id, x.Resumen, x.Estado, x.CreadoEn }).ToListAsync(ct);
    var orden = new Orden { Id = Guid.NewGuid(), AvisoId = aviso.Id, ActivoId = activo.Id, Tenant = usuario.Tenant, Planta = usuario.Planta,
        Resumen = analisis.Resumen, Prioridad = analisis.Prioridad, CreadoEn = DateTime.UtcNow };
    aviso.Estado = "Analizado";
    db.Ordenes.Add(orden);
    db.Auditorias.Add(new Auditoria { OrdenId = orden.Id, Accion = "Creación de borrador", Actor = usuario.Nombre, Fecha = DateTime.UtcNow });
    try { await db.SaveChangesAsync(ct); }
    catch (DbUpdateException) { return Results.Conflict(new { error = "No se pudo crear el borrador; comprueba si ya existe." }); }
    return Results.Ok(new { analisis, orden, historial, resultado.Consultas, requiereRevisionHumana = true });
});

api.MapPut("/ordenes/{id:guid}", async (Guid id, EdicionOrden entrada, HttpContext contexto, BaseDatos db, CancellationToken ct) =>
{
    var usuario = ObtenerUsuario(contexto);
    if (usuario.Rol != "Responsable") return Results.StatusCode(403);
    if (string.IsNullOrWhiteSpace(entrada.Resumen) || entrada.Resumen.Length > 1000 || !new[] { "low", "medium", "high", "urgent", "unknown" }.Contains(entrada.Prioridad))
        return Results.BadRequest(new { error = "Resumen o prioridad inválidos." });
    var orden = await db.Ordenes.SingleOrDefaultAsync(x => x.Id == id && x.Tenant == usuario.Tenant && x.Planta == usuario.Planta, ct);
    if (orden is null) return Results.NotFound();
    if (orden.Estado != "Borrador") return Results.Conflict();
    orden.Resumen = entrada.Resumen.Trim(); orden.Prioridad = entrada.Prioridad; orden.Version++;
    db.Auditorias.Add(new Auditoria { OrdenId = id, Accion = "Edición", Actor = usuario.Nombre, Fecha = DateTime.UtcNow });
    try { await db.SaveChangesAsync(ct); } catch (DbUpdateConcurrencyException) { return Results.Conflict(); }
    return Results.Ok(orden);
});

api.MapPost("/ordenes/{id:guid}/{accion}", async (Guid id, string accion, DecisionOrden entrada, HttpContext contexto, BaseDatos db, CancellationToken ct) =>
{
    var usuario = ObtenerUsuario(contexto);
    if (usuario.Rol != "Responsable") return Results.StatusCode(403);
    if (accion is not ("aprobar" or "rechazar")) return Results.NotFound();
    if (accion == "rechazar" && (string.IsNullOrWhiteSpace(entrada.Motivo) || entrada.Motivo.Length > 1000))
        return Results.BadRequest(new { error = "Indica un motivo de rechazo de hasta 1000 caracteres." });
    var orden = await db.Ordenes.SingleOrDefaultAsync(x => x.Id == id && x.Tenant == usuario.Tenant && x.Planta == usuario.Planta, ct);
    if (orden is null) return Results.NotFound();
    if (orden.Estado != "Borrador") return Results.Conflict();
    orden.Estado = accion == "aprobar" ? "Aprobada" : "Rechazada"; orden.Version++;
    db.Auditorias.Add(new Auditoria { OrdenId = id, Accion = orden.Estado, Actor = usuario.Nombre, Motivo = entrada.Motivo, Fecha = DateTime.UtcNow });
    try { await db.SaveChangesAsync(ct); } catch (DbUpdateConcurrencyException) { return Results.Conflict(); }
    return Results.Ok(orden);
});

aplicacion.Run();

static Usuario ObtenerUsuario(HttpContext contexto) => (Usuario)contexto.Items["usuario"]!;
static bool ClavesIguales(string? esperada, string proporcionada) =>
    !string.IsNullOrWhiteSpace(esperada) && !string.IsNullOrWhiteSpace(proporcionada) &&
    CryptographicOperations.FixedTimeEquals(Encoding.UTF8.GetBytes(esperada), Encoding.UTF8.GetBytes(proporcionada));

record Usuario(string Nombre, string Tenant, string Planta, string Rol);
record NuevoAviso(string? CodigoActivo, string Descripcion);
record EdicionOrden(string Resumen, string Prioridad);
record DecisionOrden(string? Motivo);
public partial class Program;
