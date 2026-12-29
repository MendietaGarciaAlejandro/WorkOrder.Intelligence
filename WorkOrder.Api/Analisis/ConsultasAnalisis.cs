using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using WorkOrder.Api.Datos;

namespace WorkOrder.Api.Analisis;

public sealed record ContextoAnalisis(string Tenant, string Planta, string? CodigoActivo);
public sealed record ConsultaRealizada(string Herramienta, string Resultado);

public sealed class ConsultasAnalisis(BaseDatos db)
{
    private const string Detalles = "get_asset_details";
    private const string Historial = "get_recent_work_orders";
    private const int MaximoOrdenes = 5;

    internal static readonly object[] Definiciones =
    [
        Definir(Detalles, "Consulta el código y nombre del activo del aviso."),
        Definir(Historial, "Consulta fecha y estado de hasta cinco órdenes recientes del activo del aviso.")
    ];

    internal async Task<(object Datos, string Resumen, bool Error)> EjecutarAsync(
        string? nombre, JsonElement entrada, ContextoAnalisis contexto, CancellationToken cancelacion)
    {
        if (nombre is not (Detalles or Historial) || entrada.ValueKind != JsonValueKind.Object)
            return (new { error = "Consulta no permitida." }, "Consulta no permitida.", true);

        var propiedades = entrada.EnumerateObject().ToArray();
        if (propiedades.Length != 1 || propiedades[0].Name != "asset_code" ||
            propiedades[0].Value.ValueKind != JsonValueKind.String ||
            contexto.CodigoActivo is not { Length: > 0 and <= 80 } codigo ||
            propiedades[0].Value.GetString() != codigo)
            return (new { error = "Argumentos no permitidos." }, "Argumentos no permitidos.", true);

        var activo = await db.Activos.AsNoTracking().SingleOrDefaultAsync(
            x => x.Tenant == contexto.Tenant && x.Planta == contexto.Planta && x.Codigo == codigo, cancelacion);
        if (activo is null)
            return (new { error = "Activo no disponible." }, "Activo no disponible.", true);

        if (nombre == Detalles)
            return (new { activo.Codigo, activo.Nombre }, $"Activo {activo.Codigo}: {activo.Nombre}", false);

        var ordenes = await db.Ordenes.AsNoTracking()
            .Where(x => x.Tenant == contexto.Tenant && x.Planta == contexto.Planta && x.ActivoId == activo.Id)
            .OrderByDescending(x => x.CreadoEn).ThenBy(x => x.Id).Take(MaximoOrdenes)
            .Select(x => new { x.Estado, x.CreadoEn }).ToListAsync(cancelacion);
        var recientes = ordenes.Select(x => new { x.Estado, Fecha = DateOnly.FromDateTime(x.CreadoEn) }).ToArray();
        var resumen = recientes.Length == 0 ? "Sin órdenes recientes."
            : string.Join(", ", recientes.Select(x => $"{x.Fecha:yyyy-MM-dd} · {x.Estado}"));
        return (new { ordenes = recientes }, resumen, false);
    }

    private static object Definir(string nombre, string descripcion) => new
    {
        name = nombre,
        description = descripcion,
        strict = true,
        input_schema = new
        {
            type = "object",
            additionalProperties = false,
            properties = new { asset_code = new { type = "string" } },
            required = new[] { "asset_code" }
        }
    };

    internal static string NombreVisible(string? nombre) =>
        nombre is Detalles or Historial ? nombre : "Herramienta desconocida";
}
