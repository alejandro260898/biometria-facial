#!/bin/bash

# Script para configurar variables de entorno

echo "🔧 Configuración de variables de entorno para ek-biometria-facial"
echo "=================================================================="
echo ""

# Verificar si ya existe .env
if [ -f .env ]; then
    echo "⚠️  El archivo .env ya existe."
    read -p "¿Deseas sobrescribirlo? (y/N): " overwrite
    if [[ ! $overwrite =~ ^[Yy]$ ]]; then
        echo "❌ Configuración cancelada."
        exit 0
    fi
fi

# Copiar template
cp env.template .env
echo "✅ Archivo .env creado desde template"
echo ""

# Solicitar DIGITALOCEAN_ACCESS_TOKEN
echo "📝 Configuración de DigitalOcean"
echo "--------------------------------"
echo "Para obtener tu token de acceso:"
echo "1. Ve a: https://cloud.digitalocean.com/account/api/tokens"
echo "2. Haz clic en 'Generate New Token'"
echo "3. Marca permisos Read y Write"
echo "4. Copia el token generado"
echo ""
read -p "DIGITALOCEAN_ACCESS_TOKEN: " token

if [ -z "$token" ]; then
    echo "❌ El token no puede estar vacío"
    rm .env
    exit 1
fi

# Reemplazar en .env
sed -i.bak "s|DIGITALOCEAN_ACCESS_TOKEN=tu_token_aqui|DIGITALOCEAN_ACCESS_TOKEN=$token|g" .env
rm .env.bak 2>/dev/null

echo ""
echo "📝 ID del Cluster de Kubernetes"
echo "--------------------------------"
echo "Cluster ID actual: 2a30d431-978e-4919-a052-2170dfb8ec05"
read -p "¿Deseas usar este cluster ID? (Y/n): " use_default

if [[ $use_default =~ ^[Nn]$ ]]; then
    read -p "Ingresa tu CLUSTER_ID: " cluster_id
    if [ ! -z "$cluster_id" ]; then
        sed -i.bak "s|CLUSTER_ID=2a30d431-978e-4919-a052-2170dfb8ec05|CLUSTER_ID=$cluster_id|g" .env
        rm .env.bak 2>/dev/null
    fi
fi

echo ""
echo "✅ Configuración completada!"
echo ""
echo "📋 Próximos pasos:"
echo "1. Verificar configuración: cat .env | grep -v 'ACCESS_TOKEN'"
echo "2. Levantar servicios: docker compose up -d"
echo "3. Ver logs: docker compose logs -f"
echo "4. Probar API: curl -H 'x-api-key: 3uREk@-_-SigMA.2025' http://localhost:8000/api/nodo-potente/estado"
echo ""
echo "⚠️  IMPORTANTE: Nunca subas el archivo .env a git"
