from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse
from pathlib import Path
import uuid
import imghdr
from datetime import datetime, timedelta, timezone

router = APIRouter()

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

def generar_nombre_con_fecha(extension: str = "") -> str:
    tz_offset = timezone(timedelta(hours=-6))
    fecha_actual = datetime.now(tz_offset)
    fecha_formateada = fecha_actual.strftime("%Y-%m-%d %H:%M:%S")
    nombre_seguro = fecha_formateada.replace(" ", "_").replace(":", "-")
    return f"{nombre_seguro}{extension}"

async def guardar_imagen(archivo_path: str, tipo: str = "registro", usuario_id: str = None) -> str | None:
    try:
        if not Path(archivo_path).exists():
            return None
            
        if imghdr.what(archivo_path) is None:
            return None
            
        ext = Path(archivo_path).suffix

        if tipo == "acceso":
            filename = f"{tipo}_{generar_nombre_con_fecha(ext)}"
        else:
            filename = f"{tipo}_{usuario_id}{ext}"

        destino_path = UPLOAD_DIR / filename
        

        import shutil
        shutil.copy2(archivo_path, destino_path)
        
        if imghdr.what(destino_path) is None:
            destino_path.unlink(missing_ok=True)
            return None
            
        return filename
        
    except Exception:
        return None

@router.post("/upload")
async def upload_image(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "Solo se permiten imágenes")

    ext = Path(file.filename).suffix
    filename = generar_nombre_con_fecha(ext)
    path = UPLOAD_DIR / filename

    with path.open("wb") as f:
        while chunk := await file.read(1024*1024):
            f.write(chunk)

    if imghdr.what(path) is None:
        path.unlink(missing_ok=True)
        raise HTTPException(400, "Archivo no es imagen válida")

    return {"filename": filename, "url": f"/media/{filename}"}

# Opción B) (alternativa) Endpoint explícito para servir por nombre
@router.get("/{filename}")
def get_image(filename: str):
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "No encontrada")
    return FileResponse(path)
