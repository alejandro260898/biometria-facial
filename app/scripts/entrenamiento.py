from ultralytics import YOLO

# Cargar modelo base (pre-entrenado de Ultralytics)
modelo = YOLO('yolov8n.pt')

# =============================================================================
# ENTRENAMIENTO ACTUAL: LENTES OSCUROS / SUNGLASSES
# Clases del dataset: ['0', '2'] (probablemente sunglasses)
# =============================================================================
CARPETA_ACTUAL = 'lentes_oscuros'
NOMBRE_MODELO = 'lentes_oscuros_v1'

resultados = modelo.train(
    data=f'/app/app/dataset/{CARPETA_ACTUAL}/data.yaml',
    epochs=50,
    imgsz=640,
    batch=16,
    name=NOMBRE_MODELO,
    project='runs/train'
)

# El modelo entrenado se guarda en:
# runs/train/lentes_oscuros_v1/weights/best.pt
# Mover a: app/models/detectores/lentes_oscuros.pt