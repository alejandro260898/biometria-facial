"""
Script de migración: convertir embeddings de separador ';' a ',' en la tabla biometrias.

Uso:
  python scripts/migrar_embeddings_semicolon_to_comma.py --dry-run   # Solo simular
  python scripts/migrar_embeddings_semicolon_to_comma.py            # Ejecutar migración

Requiere DATABASE_URL en .env (misma que Face-Ticket-Web).
"""
import asyncio
import os
import sys

# Cargar .env si existe
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import asyncpg


async def migrar_embeddings(dry_run: bool = True) -> int:
    """
    Convierte biometria de ';' a ',' en registros que contengan punto y coma.
    Retorna la cantidad de registros actualizados.
    """
    url = os.getenv("DATABASE_URL")
    if not url:
        print("ERROR: DATABASE_URL no está configurada. Configúrala en .env")
        sys.exit(1)

    conn = await asyncpg.connect(url)

    try:
        # Contar registros afectados
        count_row = await conn.fetchrow(
            """
            SELECT COUNT(*) FROM biometrias
            WHERE biometria IS NOT NULL AND biometria LIKE '%;%'
            """
        )
        total = count_row["count"] or 0

        if total == 0:
            print("No hay registros con separador ';' para migrar.")
            return 0

        print(f"Registros a migrar: {total}")

        if dry_run:
            print("[DRY-RUN] Ejecución simulada. Usa sin --dry-run para aplicar cambios.")
            return total

        # Ejecutar UPDATE
        result = await conn.execute(
            """
            UPDATE biometrias
            SET biometria = REPLACE(biometria, ';', ',')
            WHERE biometria IS NOT NULL AND biometria LIKE '%;%'
            """
        )
        # Parsear "UPDATE N" de la respuesta
        actualizados = int(result.split()[-1]) if result else 0
        print(f"Migración completada: {actualizados} registros actualizados.")
        return actualizados
    finally:
        await conn.close()


def main():
    dry_run = "--dry-run" in sys.argv
    asyncio.run(migrar_embeddings(dry_run=dry_run))


if __name__ == "__main__":
    main()
