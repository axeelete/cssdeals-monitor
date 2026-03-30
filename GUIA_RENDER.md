# Guía: Deploy en Render.com (Gratis, 24/7)

## Paso 1: Crear cuenta en Render
1. Ve a [render.com](https://render.com) y creá una cuenta (podés usar GitHub)

## Paso 2: Subir código a GitHub
1. Creá un repositorio nuevo en GitHub (puede ser privado)
2. Subí los 3 archivos de esta carpeta:
   - `cssdeals_monitor.py`
   - `requirements.txt`
   - `render.yaml`

## Paso 3: Crear el servicio en Render
1. En Render, hacé click en **"New" → "Background Worker"**
2. Conectá tu repositorio de GitHub
3. Configuración:
   - **Name:** `cssdeals-monitor`
   - **Runtime:** Python
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python cssdeals_monitor.py`
   - **Plan:** Free

## Paso 4: Variables de entorno
En la sección **"Environment"** del servicio, agregá:

| Key                 | Value                          |
|---------------------|--------------------------------|
| TELEGRAM_BOT_TOKEN  | (tu token de @BotFather)       |
| TELEGRAM_CHAT_ID    | (tu chat ID de Telegram)       |
| CHECK_INTERVAL      | 120                            |

## Paso 5: Deploy
Hacé click en **"Create Background Worker"** y listo. Render va a instalar las dependencias y ejecutar el script automáticamente.

## Notas importantes
- El plan gratuito de Render tiene un límite de horas pero para un Background Worker liviano suele alcanzar
- Los logs los podés ver en el dashboard de Render
- Si el servicio se reinicia, hace un escaneo inicial nuevo (no notifica productos viejos)
- Para detenerlo, simplemente suspendé el servicio desde el dashboard
