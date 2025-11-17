# Backend S.A.N.D.R.A.

Backend del sistema S.A.N.D.R.A. para recepción de SMS y gestión de alertas.

## Estructura

```
backend/
├── sms_receiver.py      # Receptor de SMS desde módulo GSM
├── sms_parser.py        # Parser de mensajes SMS
├── database.py          # Gestión de base de datos SQLite
├── api_server.py        # Servidor HTTP y WebSocket
├── main.py              # Punto de entrada principal
├── requirements.txt     # Dependencias Python
├── config/             # Archivos de configuración
│   ├── gsm_config.json
│   └── system_config.json
└── logs/               # Archivos de log (se crea automáticamente)
```

## Instalación

1. Instalar dependencias:
```bash
cd backend
pip3 install -r requirements.txt
```

2. Crear directorios necesarios:
```bash
mkdir -p logs data
```

3. Configurar permisos para puerto serial (si es necesario):
```bash
sudo usermod -a -G dialout $USER
# Reiniciar sesión o ejecutar: newgrp dialout
```

## Uso

### Ejecutar sistema completo

```bash
python3 main.py
```

Esto iniciará:
- Servidor API en http://0.0.0.0:5000
- Receptor de SMS (si el módulo GSM está conectado)

### Ejecutar componentes individuales

#### Receptor de SMS solamente:
```bash
python3 sms_receiver.py --port /dev/ttyUSB0
```

#### Servidor API solamente:
```bash
python3 api_server.py --host 0.0.0.0 --port 5000
```

#### Parser de SMS (pruebas):
```bash
python3 sms_parser.py
```

#### Base de datos (pruebas):
```bash
python3 database.py
```

## Endpoints API

### REST

- `GET /api/health` - Estado del servidor
- `GET /api/alertas` - Listar alertas
- `GET /api/alertas/<id>` - Obtener alerta específica
- `GET /api/alertas/activas` - Alertas activas
- `POST /api/alertas/<id>/confirmar` - Confirmar alerta
- `POST /api/alertas/<id>/resolver` - Resolver alerta
- `GET /api/estadisticas` - Estadísticas del sistema
- `GET /api/usuarios/<id>` - Información de usuario
- `GET /api/usuarios` - Listado paginado de usuarios (requiere token)

### WebSocket

- `connect` - Conectar al servidor
- `subscribe_alertas` - Suscribirse a actualizaciones
- `nueva_alerta` - Evento cuando llega nueva alerta
- `alerta_actualizada` - Evento cuando se actualiza una alerta
- `estadisticas_actualizadas` - Estadísticas actualizadas

## Configuración

Editar archivos en `config/`:

- `gsm_config.json`: Configuración del módulo GSM
- `system_config.json`: Configuración general del sistema

## Formato de Mensajes SMS

El sistema espera mensajes en el formato:

```
SAND-{ID}|LAT:{latitud}|LON:{longitud}|{tipo}
```

Ejemplos:
- `SAND-001|LAT:-25.7423|LON:-59.1102|SOS`
- `SAND-005|LAT:-25.7448|LON:-59.1089|EXTRAVIADO`
- `SAND-123|LAT:-25.7400|LON:-59.1100|CANCELAR`

## Troubleshooting

### Módulo GSM no detectado

1. Verificar conexión USB: `lsusb`
2. Verificar puerto serial: `dmesg | grep tty`
3. Verificar permisos: `ls -l /dev/ttyUSB*`
4. Agregar usuario al grupo dialout: `sudo usermod -a -G dialout $USER`

### Error de permisos en base de datos

Asegurarse de que el directorio `data/` tiene permisos de escritura:
```bash
chmod 755 data/
```

### Puerto ya en uso

Si el puerto 5000 está ocupado, cambiar en `api_server.py` o usar:
```bash
python3 api_server.py --port 5001
```

## Logs

Los logs se guardan en `logs/`:
- `main.log` - Log principal del sistema
- `sms_receiver.log` - Log del receptor de SMS
- `api_server.log` - Log del servidor API


