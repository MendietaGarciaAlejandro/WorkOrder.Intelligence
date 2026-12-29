var constructor = WebApplication.CreateBuilder(args);
var aplicacion = constructor.Build();

aplicacion.MapGet("/api/estado", () => Results.Ok(new { estado = "disponible" }));

aplicacion.Run();
