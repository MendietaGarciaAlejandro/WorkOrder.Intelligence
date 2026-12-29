using Microsoft.EntityFrameworkCore;

namespace WorkOrder.Api.Datos;

public sealed class BaseDatos(DbContextOptions<BaseDatos> opciones) : DbContext(opciones)
{
    public DbSet<Activo> Activos => Set<Activo>();
    public DbSet<Aviso> Avisos => Set<Aviso>();
    public DbSet<Orden> Ordenes => Set<Orden>();
    public DbSet<Auditoria> Auditorias => Set<Auditoria>();

    protected override void OnModelCreating(ModelBuilder modelo)
    {
        modelo.Entity<Activo>().HasIndex(x => new { x.Tenant, x.Planta, x.Codigo }).IsUnique();
        modelo.Entity<Orden>().HasIndex(x => x.AvisoId).IsUnique();
        modelo.Entity<Orden>().Property(x => x.Version).IsConcurrencyToken();
        modelo.Entity<Activo>().HasData(
            new Activo { Id = 1, Tenant = "DEMO-METAL", Planta = "MAD-01", Codigo = "PH-03", Nombre = "Prensa hidráulica" },
            new Activo { Id = 2, Tenant = "DEMO-METAL", Planta = "MAD-01", Codigo = "B-104", Nombre = "Bomba" },
            new Activo { Id = 3, Tenant = "DEMO-METAL", Planta = "MAD-01", Codigo = "CA-02", Nombre = "Compresor" },
            new Activo { Id = 4, Tenant = "DEMO-OTRO", Planta = "BCN-01", Codigo = "PH-03", Nombre = "Prensa ficticia de otra planta" });
    }
}

public sealed class Activo
{
    public int Id { get; set; }
    public string Tenant { get; set; } = "";
    public string Planta { get; set; } = "";
    public string Codigo { get; set; } = "";
    public string Nombre { get; set; } = "";
}

public sealed class Aviso
{
    public Guid Id { get; set; }
    public string Tenant { get; set; } = "";
    public string Planta { get; set; } = "";
    public string? CodigoActivo { get; set; }
    public string Descripcion { get; set; } = "";
    public DateTime CreadoEn { get; set; }
    public string Estado { get; set; } = "Recibido";
    public string? AnalisisJson { get; set; }
    public string? Modelo { get; set; }
    public int? TokensEntrada { get; set; }
    public int? TokensSalida { get; set; }
    public long? LatenciaMs { get; set; }
}

public sealed class Orden
{
    public Guid Id { get; set; }
    public Guid AvisoId { get; set; }
    public int ActivoId { get; set; }
    public string Tenant { get; set; } = "";
    public string Planta { get; set; } = "";
    public string Estado { get; set; } = "Borrador";
    public string Resumen { get; set; } = "";
    public string Prioridad { get; set; } = "";
    public DateTime CreadoEn { get; set; }
    public int Version { get; set; }
}

public sealed class Auditoria
{
    public long Id { get; set; }
    public Guid OrdenId { get; set; }
    public string Accion { get; set; } = "";
    public string Actor { get; set; } = "";
    public string? Motivo { get; set; }
    public DateTime Fecha { get; set; }
}
